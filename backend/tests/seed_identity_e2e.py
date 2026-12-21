"""Seed synthetic accounts in the dedicated real_estate_e2e Compose database."""

import asyncio
from hashlib import sha256
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import create_database_engine, database_loop_factory
from real_estate_ai.modules.identity.cli import first_admin
from real_estate_ai.modules.identity.markers import publish_marker
from real_estate_ai.modules.identity.repositories import execute, one
from real_estate_ai.modules.identity.security import HASHER, encode_token, token_digest


def fixture_bytes(purpose: str, index: int) -> bytes:
    return sha256(f"identity-e2e-{purpose}-{index}".encode()).digest()


async def seed_reserved_change(
    db: AsyncSession,
    index: int,
    password: str,
    new_password: str | None,
) -> tuple[UUID, UUID] | None:
    account, applied, pending, session = (UUID(int=base + index) for base in (0, 100, 200, 300))
    operation = UUID(int=400 + index) if new_password is None else None
    target = f"identity-e2e-changed-{index}@example.com" if operation else None
    created = await one(
        db,
        """
        INSERT INTO accounts (
            id, email, password_hash, role, status, email_verified_at,
            applied_change_id, pending_change_id, pending_profile_session_id,
            pending_password_hash, pending_email_token_id, pending_email
        ) VALUES (
            :id, :email, :password, 'client', 'active', statement_timestamp(),
            :applied, :pending, :session, :new_password, :operation, :target
        ) ON CONFLICT (id) DO NOTHING RETURNING id
        """,
        id=account,
        email=f"identity-e2e-{index}@example.com",
        password=password,
        applied=applied,
        pending=pending,
        session=session,
        new_password=new_password,
        operation=operation,
        target=target,
    )
    if created is None:
        return None
    await execute(
        db,
        """
        INSERT INTO auth_sessions (
            id, account_id, token_hash, csrf_token, security_version, created_at,
            last_seen_at, expires_at
        ) VALUES (
            :session, :account, :digest, :csrf, 0, statement_timestamp(),
            statement_timestamp(), statement_timestamp() + interval '1 day'
        )
        """,
        session=session,
        account=account,
        digest=token_digest(encode_token(fixture_bytes("session", index))),
        csrf=fixture_bytes("csrf", index),
    )
    if operation is not None:
        await execute(
            db,
            """
            INSERT INTO account_tokens (
                id, account_id, purpose, target_email, security_version, token_hash,
                created_at, operation_expires_at, issued_at, expires_at
            ) VALUES (
                :id, :account, 'email_change', :target, 0, :digest,
                statement_timestamp(), statement_timestamp() + interval '1 day',
                statement_timestamp(), statement_timestamp() + interval '1 day'
            )
            """,
            id=operation,
            account=account,
            target=target,
            digest=token_digest(encode_token(fixture_bytes("email", index))),
        )
    return account, applied


async def seed() -> None:
    settings = Settings.from_environment()
    if settings.db_name != "real_estate_e2e":
        raise SystemExit("Identity seed requires the dedicated E2E database")
    engine = create_database_engine(settings)
    try:
        password = HASHER.hash("synthetic rooftop snowcap")
        new_password = HASHER.hash("synthetic meadow beyond the ridge")
        sessions = async_sessionmaker(engine)
        async with sessions.begin() as db:
            for index in (1, 2, 6):
                await execute(
                    db,
                    """
                    INSERT INTO accounts (id, email, password_hash, role, status, email_verified_at)
                    VALUES (:id, :email, :password, 'client', 'active', clock_timestamp())
                    ON CONFLICT (id) DO NOTHING
                    """,
                    id=UUID(int=index),
                    email=f"identity-e2e-{index}@example.com",
                    password=password,
                )
            markers = [
                await seed_reserved_change(
                    db, index, password, new_password if index != 4 else None
                )
                for index in (3, 4, 5)
            ]
        for marker in markers:
            if marker is not None:
                await asyncio.to_thread(publish_marker, settings.security_marker_dir, *marker, None)
        await first_admin(sessions, settings.security_marker_dir, "admin-e2e@example.com", password)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed(), loop_factory=database_loop_factory)
