import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from http import HTTPStatus
from pathlib import Path
from uuid import UUID, uuid4

from procrastinate.tasks import Task
from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from real_estate_ai.infrastructure.queue import enqueue_in_transaction

from .markers import MarkerConflict, publish_marker, sync_directory
from .public import Actor, IdentityError
from .rate_limits import Bucket
from .repositories import audit, execute, one, server_time
from .security import new_password, normalize_password, token_digest
from .services import Cookies, Identity, lock_accounts, resolve_login_session, revalidate_actor
from .verification_mail import PURPOSE, VERIFY_TTL, current_verification, eligible_pending

CONSENT_VERSION = "local-demo-v1"
INVALID_TOKEN = (HTTPStatus.UNPROCESSABLE_CONTENT, "INVALID_OR_EXPIRED_TOKEN")


@dataclass(frozen=True, slots=True)
class VerificationReservation:
    change: UUID
    previous: UUID
    operation: UUID

    @classmethod
    def read(cls, account: RowMapping) -> VerificationReservation | None:
        if account.pending_verification_id is None:
            return None
        return cls(
            account.pending_change_id,
            account.pending_verification_previous_id,
            account.pending_verification_id,
        )


class Registration:
    def __init__(self, identity: Identity, mail: Task, journal: Path):
        self.identity = identity
        self.sessions = identity.sessions
        self.mail = mail
        self.journal = journal

    async def guest(self, db: AsyncSession, cookies: Cookies, csrf: str | None) -> Actor:
        current = await resolve_login_session(db, cookies, csrf)
        if current.actor.kind != "guest":
            raise IdentityError(HTTPStatus.FORBIDDEN, "ACCESS_DENIED")
        return current.actor

    async def _publish(self, account: UUID, change: UUID, previous: UUID | None) -> None:
        try:
            await asyncio.to_thread(publish_marker, self.journal, account, change, previous)
        except (OSError, MarkerConflict, UnicodeError) as error:
            raise IdentityError(HTTPStatus.SERVICE_UNAVAILABLE, "SERVICE_UNAVAILABLE") from error

    async def _enqueue(self, db: AsyncSession, account: RowMapping, now: datetime) -> None:
        operation = uuid4()
        deadline = min(now + VERIFY_TTL, account.pending_expires_at)
        await execute(
            db,
            """
            INSERT INTO account_tokens
                (id, account_id, purpose, security_version, created_at, operation_expires_at)
            VALUES (:id, :account, :purpose, :version, :now, :deadline)
            """,
            id=operation,
            account=account.id,
            purpose=PURPOSE,
            version=account.security_version,
            now=now,
            deadline=deadline,
        )
        await enqueue_in_transaction(
            db, self.mail, operation_id=str(operation), deadline=deadline.isoformat()
        )

    async def register(
        self,
        cookies: Cookies,
        csrf: str | None,
        peer: str,
        email: str,
        password: str,
        consent_version: str,
        trace_id: str,
    ) -> None:
        await self.identity.rate.consume(Bucket("register.peer", peer, 5, 3600))
        async with self.sessions.begin() as db:
            guest = await self.guest(db, cookies, csrf)
            reservation = await one(
                db,
                """
                SELECT id, password_hash, pending_change_id FROM accounts
                WHERE email = :email AND consent_version = :consent
                    AND role = 'client' AND status = 'pending'
                    AND applied_change_id IS NULL AND pending_change_id IS NOT NULL
                    AND pending_expires_at > clock_timestamp()
                """,
                email=email,
                consent=consent_version,
            )
        if consent_version != CONSENT_VERSION:
            raise IdentityError(HTTPStatus.UNPROCESSABLE_CONTENT, "VALIDATION_ERROR")
        try:
            password = new_password(password)
            password.encode("utf-8")
        except ValueError as error:
            raise IdentityError(HTTPStatus.UNPROCESSABLE_CONTENT, "WEAK_PASSWORD") from error
        try:
            await asyncio.to_thread(sync_directory, self.journal)
        except OSError as error:
            raise IdentityError(HTTPStatus.SERVICE_UNAVAILABLE, "SERVICE_UNAVAILABLE") from error
        if reservation is None:
            password_hash = await self.identity.passwords.hash(password)
            reservation = await self._reserve_registration(
                guest, email, password_hash, consent_version
            )
        else:
            valid, _ = await self.identity.passwords.verify(reservation.password_hash, password)
            if not valid:
                return
        if reservation is None:
            return

        await self._publish(reservation.id, reservation.pending_change_id, None)
        async with self.sessions.begin() as db:
            await lock_accounts(db, reservation.id)
            await revalidate_actor(db, guest)
            now = await server_time(db)
            account = await one(
                db,
                """
                UPDATE accounts SET applied_change_id = :change, pending_change_id = NULL,
                    updated_at = :now
                WHERE id = :id AND pending_change_id = :change AND applied_change_id IS NULL
                    AND role = 'client' AND status = 'pending' AND password_hash = :password
                    AND consent_version = :consent AND pending_expires_at > :now
                RETURNING *
                """,
                id=reservation.id,
                change=reservation.pending_change_id,
                password=reservation.password_hash,
                consent=consent_version,
                now=now,
            )
            if account is not None:
                await self._enqueue(db, account, now)
                await audit(db, "client_registered", "success", account.id, trace_id)

    async def _reserve_registration(
        self, guest: Actor, email: str, password_hash: str, consent_version: str
    ) -> RowMapping | None:
        account_id, change = uuid4(), uuid4()
        async with self.sessions.begin() as db:
            await revalidate_actor(db, guest)
            now = await server_time(db)
            return await one(
                db,
                """
                INSERT INTO accounts (
                    id, email, password_hash, role, status, pending_change_id, pending_expires_at,
                    consent_version, consented_at
                ) VALUES (
                    :id, :email, :password, 'client', 'pending', :change, :deadline, :consent, :now
                ) ON CONFLICT (email) DO NOTHING RETURNING id, pending_change_id, password_hash
                """,
                id=account_id,
                email=email,
                password=password_hash,
                change=change,
                deadline=now + timedelta(days=7),
                consent=consent_version,
                now=now,
            )

    async def resend(self, cookies: Cookies, csrf: str | None, peer: str, email: str) -> None:
        await self.identity.rate.consume(Bucket("resend.peer", peer, 30, 3600))
        async with self.sessions.begin() as db:
            guest = await self.guest(db, cookies, csrf)
        await self.identity.rate.consume(Bucket("resend.email", email, 3, 3600))

        async with self.sessions.begin() as db:
            account = await one(
                db, "SELECT * FROM accounts WHERE email = :email FOR UPDATE", email=email
            )
            await revalidate_actor(db, guest)
            now = await server_time(db)
            if not eligible_pending(account, now):
                return
            if account.pending_change_id is not None:
                if account.pending_verification_id is None:
                    return
                reserved = await one(
                    db,
                    """
                    SELECT id FROM account_tokens WHERE id = :id AND expires_at > :now
                        AND used_at IS NULL AND revoked_at IS NULL
                    """,
                    id=account.pending_verification_id,
                    now=now,
                )
                if reserved is not None:
                    return
            await execute(
                db,
                """
                UPDATE account_tokens SET revoked_at = :now, delivery_state = 'cancelled'
                WHERE account_id = :id AND purpose = :purpose
                    AND used_at IS NULL AND revoked_at IS NULL
                """,
                id=account.id,
                purpose=PURPOSE,
                now=now,
            )
            await self._enqueue(db, account, now)

    async def verify(
        self,
        cookies: Cookies,
        csrf: str | None,
        peer: str,
        token: str,
        password: str,
        trace_id: str,
    ) -> None:
        await self.identity.rate.consume(Bucket("verify.peer", peer, 50, 900))
        async with self.sessions.begin() as db:
            guest = await self.guest(db, cookies, csrf)
        await self.identity.rate.consume(Bucket("verify.guest", str(guest.id), 10, 900))

        digest = token_digest(token)
        async with self.sessions.begin() as db:
            snapshot = await one(
                db,
                """
                SELECT a.*, t.id AS operation_id FROM account_tokens AS t
                JOIN accounts AS a ON a.id = t.account_id
                WHERE t.token_hash = :digest AND t.purpose = :purpose
                """,
                digest=digest,
                purpose=PURPOSE,
            )
        password = normalize_password(password)
        valid, replacement = await self.identity.passwords.verify(
            snapshot.password_hash if snapshot is not None and 15 <= len(password) <= 128 else None,
            password if 15 <= len(password) <= 128 else "invalid input",
        )
        if not valid or snapshot is None:
            raise IdentityError(*INVALID_TOKEN)

        async with self.sessions.begin() as db:
            account = (await lock_accounts(db, snapshot.id)).get(snapshot.id)
            await revalidate_actor(db, guest)
            operation = await self._check_token(db, account, snapshot, digest)
            reservation = VerificationReservation.read(account)
            if reservation is None:
                reservation = await self._reserve_verification(
                    db, account.id, operation.id, account.applied_change_id
                )

        if reservation.operation != operation.id:
            reservation = await self._supersede_verification(guest, snapshot, digest, reservation)

        await self._publish(snapshot.id, reservation.change, reservation.previous)
        async with self.sessions.begin() as db:
            account = (await lock_accounts(db, snapshot.id)).get(snapshot.id)
            await revalidate_actor(db, guest)
            operation = await self._check_token(db, account, snapshot, digest)
            if VerificationReservation.read(account) != reservation:
                raise IdentityError(*INVALID_TOKEN)
            now = await server_time(db)
            if now >= operation.expires_at or now >= account.pending_expires_at:
                raise IdentityError(*INVALID_TOKEN)
            await execute(
                db,
                "UPDATE account_tokens SET used_at = :now WHERE id = :id",
                id=operation.id,
                now=now,
            )
            await execute(
                db,
                """
                UPDATE accounts SET status = 'active', email_verified_at = :now, updated_at = :now,
                    pending_expires_at = NULL, applied_change_id = :change,
                    pending_change_id = NULL, pending_verification_id = NULL,
                    pending_verification_previous_id = NULL, password_hash = :password,
                    security_version = security_version + 1
                WHERE id = :id
                """,
                id=account.id,
                now=now,
                change=reservation.change,
                password=replacement or snapshot.password_hash,
            )
            await audit(db, "client_email_verified", "success", account.id, trace_id)

    async def _reserve_verification(
        self, db: AsyncSession, account: UUID, operation: UUID, previous: UUID
    ) -> VerificationReservation:
        reservation = VerificationReservation(uuid4(), previous, operation)
        await execute(
            db,
            """
            UPDATE accounts SET pending_change_id = :change, pending_verification_id = :operation,
                pending_verification_previous_id = :previous
            WHERE id = :account
            """,
            change=reservation.change,
            operation=operation,
            previous=previous,
            account=account,
        )
        return reservation

    async def _supersede_verification(
        self, guest: Actor, snapshot: RowMapping, digest: bytes, previous: VerificationReservation
    ) -> VerificationReservation:
        # Fence delayed publication of the previous reservation by durably reconciling its
        # known marker. The database remains closed and the expired token is never consumed.
        await self._publish(snapshot.id, previous.change, previous.previous)
        async with self.sessions.begin() as db:
            account = (await lock_accounts(db, snapshot.id)).get(snapshot.id)
            await revalidate_actor(db, guest)
            operation = await self._check_token(db, account, snapshot, digest)
            current = VerificationReservation.read(account)
            if current == previous:
                return await self._reserve_verification(
                    db, account.id, operation.id, previous.change
                )
            if current is None or current.operation != operation.id:
                raise IdentityError(*INVALID_TOKEN)
            return current

    async def _check_token(
        self, db: AsyncSession, account: RowMapping | None, snapshot: RowMapping, digest: bytes
    ) -> RowMapping:
        operation = await one(
            db, "SELECT * FROM account_tokens WHERE id = :id FOR UPDATE", id=snapshot.operation_id
        )
        now = await server_time(db)
        if (
            not current_verification(account, operation, now)
            or operation.token_hash is None
            or bytes(operation.token_hash) != digest
            or now >= operation.expires_at
            or account.password_hash != snapshot.password_hash
            or account.applied_change_id != snapshot.applied_change_id
            or (account.pending_change_id is not None and account.pending_verification_id is None)
        ):
            raise IdentityError(*INVALID_TOKEN)
        return operation
