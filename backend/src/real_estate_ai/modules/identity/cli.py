import asyncio
import sys
import warnings
from getpass import GetPassWarning, getpass
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import create_database_engine, database_loop_factory

from .markers import MarkerConflict, publish_marker, sync_directory
from .registration import CONSENT_VERSION
from .repositories import audit, email_claimed, execute, lock_email, one
from .security import HASHER, canonical_email, new_password

ADMIN_LOCK = 32_181_012


class BootstrapConflict(Exception):
    pass


def publish_first_marker(directory: Path, account: UUID, change: UUID) -> None:
    try:
        publish_marker(directory, account, change, None)
    except MarkerConflict as error:
        raise BootstrapConflict(str(error)) from error


async def lock_admin(db: AsyncSession) -> None:
    await execute(db, "SELECT pg_advisory_xact_lock(:key)", key=ADMIN_LOCK)


async def first_admin(
    sessions: async_sessionmaker[AsyncSession],
    journal: Path,
    email: str,
    password_hash: str,
    *,
    operator_consent: bool = False,
) -> bool:
    await asyncio.to_thread(sync_directory, journal)
    account, change = uuid4(), uuid4()
    async with sessions.begin() as db:
        await lock_admin(db)
        existing = await one(
            db, "SELECT pending_change_id FROM accounts WHERE role = 'admin' LIMIT 1"
        )
        if existing is not None:
            if existing.pending_change_id is not None:
                raise BootstrapConflict("An Admin bootstrap requires operator recovery")
            return False
        await lock_email(db, email)
        if await email_claimed(db, email):
            raise BootstrapConflict("The email is already in use")
        reserved = await one(
            db,
            """
            INSERT INTO accounts (
                id, email, role, status, pending_change_id, pending_expires_at,
                consent_version, consented_at
            ) VALUES (
                :id, :email, 'admin', 'pending', :change, clock_timestamp() + interval '1 day',
                :consent, CASE WHEN :accepted THEN clock_timestamp() END
            )
            ON CONFLICT (email) DO NOTHING RETURNING id
            """,
            id=account,
            email=email,
            change=change,
            consent=CONSENT_VERSION if operator_consent else None,
            accepted=operator_consent,
        )
        if reserved is None:
            raise BootstrapConflict("The email is already in use")

    await asyncio.to_thread(publish_first_marker, journal, account, change)

    async with sessions.begin() as db:
        await lock_admin(db)
        other = await one(
            db, "SELECT id FROM accounts WHERE role = 'admin' AND id <> :id LIMIT 1", id=account
        )
        if other is not None:
            raise BootstrapConflict("An Admin already exists; reservation remains closed")
        updated = await one(
            db,
            """
            UPDATE accounts SET password_hash = :password_hash, status = 'active',
                email_verified_at = clock_timestamp(), updated_at = clock_timestamp(),
                applied_change_id = :change, pending_change_id = NULL, pending_expires_at = NULL
            WHERE id = :id AND pending_change_id = :change AND applied_change_id IS NULL
                AND status = 'pending' AND role = 'admin'
            RETURNING id
            """,
            id=account,
            change=change,
            password_hash=password_hash,
        )
        if updated is None:
            raise BootstrapConflict("The Admin reservation changed")
        await audit(db, "first_admin_created", "success", account, None)
    return True


async def run(journal: Path, email: str, password_hash: str) -> bool:
    engine = create_database_engine(Settings.from_environment())
    try:
        return await first_admin(
            async_sessionmaker(engine),
            journal,
            email,
            password_hash,
            operator_consent=True,
        )
    finally:
        await engine.dispose()


def main() -> int:
    if sys.platform != "linux" or len(sys.argv) != 1 or not sys.stdin.isatty():
        print("Run first-admin in an interactive Linux terminal.", file=sys.stderr)
        return 2
    try:
        journal = Settings.from_environment().security_marker_dir
        sync_directory(journal)
        email = canonical_email(input("Admin email: "))
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            password = new_password(getpass("Password: "))
            if password != new_password(getpass("Confirm password: ")):
                raise ValueError("Passwords differ")
        print(
            f"Согласие {CONSENT_VERSION}. Я использую синтетические данные и согласен "
            "на обработку Email и данных аккаунта для регистрации, подтверждения адреса "
            "и входа в локальную демонстрацию Real Estate AI."
        )
        if input("Подтверждаете согласие? [да/нет] ").strip().casefold() not in {"да", "yes"}:
            print("Согласие не подтверждено. Аккаунт не создан.", file=sys.stderr)
            return 2
        created = asyncio.run(
            run(journal, email, HASHER.hash(password)), loop_factory=database_loop_factory
        )
    except GetPassWarning:
        print(
            "Cannot guarantee hidden password input. Use an interactive terminal.", file=sys.stderr
        )
        return 2
    except BootstrapConflict as error:
        print(str(error), file=sys.stderr)
        return 1
    except ValueError, EOFError:
        print("Invalid email or password, or passwords differ.", file=sys.stderr)
        return 2
    except Exception:
        print("Admin bootstrap failed; check PostgreSQL and the security journal.", file=sys.stderr)
        return 1
    print("First Admin created." if created else "An Admin already exists.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
