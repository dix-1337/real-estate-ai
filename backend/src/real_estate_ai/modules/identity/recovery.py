import asyncio
import logging
from datetime import datetime
from http import HTTPStatus
from pathlib import Path
from uuid import uuid4

from procrastinate.tasks import Task
from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from real_estate_ai.infrastructure.queue import enqueue_in_transaction

from .markers import check_marker_directory, publish_security_change
from .public import IdentityError
from .rate_limits import Bucket
from .repositories import audit, execute, one, server_time
from .security import new_password, token_digest
from .services import Cookies, Identity, lock_accounts, require_guest, revalidate_actor
from .verification_mail import (
    RESET_PURPOSE,
    RESET_TTL,
    current_operation,
    eligible_recovery,
    insert_token_operation,
    revoke_token_operations,
)

INVALID_TOKEN = (HTTPStatus.UNPROCESSABLE_CONTENT, "INVALID_OR_EXPIRED_TOKEN")
logger = logging.getLogger(__name__)


class RecoveryEnqueueError(Exception):
    pass


class PasswordRecovery:
    def __init__(self, identity: Identity, mail: Task, journal: Path):
        self.identity = identity
        self.sessions = identity.sessions
        self.mail = mail
        self.journal = journal

    async def request(
        self, cookies: Cookies, csrf: str | None, peer: str, email: str, trace_id: str
    ) -> None:
        await self.identity.rate.consume(Bucket("forgot.peer", peer, 30, 3600))
        async with self.sessions.begin() as db:
            guest = await require_guest(db, cookies, csrf)
        await self.identity.rate.consume(Bucket("forgot.email", email, 3, 3600))

        try:
            async with self.sessions.begin() as db:
                account = await one(
                    db, "SELECT * FROM accounts WHERE email = :email FOR UPDATE", email=email
                )
                await revalidate_actor(db, guest)
                if not eligible_recovery(account) or account.pending_change_id is not None:
                    return
                now = await server_time(db)
                deadline = now + RESET_TTL
                await revoke_token_operations(db, account.id, now, purpose=RESET_PURPOSE)
                operation = await insert_token_operation(db, account, RESET_PURPOSE, now, deadline)
                try:
                    await enqueue_in_transaction(
                        db, self.mail, operation_id=str(operation), deadline=deadline.isoformat()
                    )
                except Exception as error:
                    raise RecoveryEnqueueError from error
        except RecoveryEnqueueError:
            # The transaction rolled back. The public acknowledgement stays uniform.
            logger.warning("Password recovery enqueue failed (trace_id=%s)", trace_id)

    async def reset(
        self,
        cookies: Cookies,
        csrf: str | None,
        peer: str,
        token: str,
        password: str,
        trace_id: str,
    ) -> None:
        await self.identity.rate.consume(Bucket("reset.peer", peer, 50, 900))
        digest = token_digest(token)
        async with self.sessions.begin() as db:
            guest = await require_guest(db, cookies, csrf)
            snapshot = await one(
                db,
                """
                SELECT a.*, t.id AS operation_id, t.security_version AS token_version,
                    t.used_at, t.revoked_at, t.expires_at, clock_timestamp() AS checked_at
                FROM account_tokens AS t JOIN accounts AS a ON a.id = t.account_id
                WHERE t.token_hash = :digest AND t.purpose = :purpose
                """,
                digest=digest,
                purpose=RESET_PURPOSE,
            )
        subject = guest.id if snapshot is None else snapshot.id
        scope = "reset.guest" if snapshot is None else "reset.account"
        await self.identity.rate.consume(Bucket(scope, str(subject), 10, 900))
        if (
            not eligible_recovery(snapshot)
            or snapshot.used_at is not None
            or snapshot.revoked_at is not None
            or snapshot.token_version != snapshot.security_version
            or snapshot.expires_at is None
            or snapshot.checked_at >= snapshot.expires_at
            or (
                snapshot.pending_change_id is not None
                and snapshot.pending_reset_token_id != snapshot.operation_id
            )
        ):
            raise IdentityError(*INVALID_TOKEN)

        try:
            password = new_password(password)
        except ValueError as error:
            raise IdentityError(HTTPStatus.UNPROCESSABLE_CONTENT, "WEAK_PASSWORD") from error

        if snapshot.pending_change_id is None:
            matches_current, _ = await self.identity.passwords.verify(
                snapshot.password_hash, password
            )
            if matches_current:
                raise IdentityError(HTTPStatus.UNPROCESSABLE_CONTENT, "WEAK_PASSWORD")
            password_hash = await self.identity.passwords.hash(password)
        else:
            password_hash = snapshot.pending_reset_password_hash
            valid, _ = await self.identity.passwords.verify(password_hash, password)
            if not valid:
                raise IdentityError(*INVALID_TOKEN)

        try:
            await asyncio.to_thread(check_marker_directory, self.journal)
        except OSError as error:
            raise IdentityError(HTTPStatus.SERVICE_UNAVAILABLE, "SERVICE_UNAVAILABLE") from error

        async with self.sessions.begin() as db:
            account = (await lock_accounts(db, snapshot.id)).get(snapshot.id)
            await revalidate_actor(db, guest)
            admitted_at = await self._check_token(db, account, snapshot, digest)
            if account.pending_change_id != snapshot.pending_change_id:
                raise IdentityError(*INVALID_TOKEN)
            change = account.pending_change_id
            if change is None:
                change = uuid4()
                await execute(
                    db,
                    """
                    UPDATE accounts SET pending_change_id = :change,
                        pending_reset_token_id = :operation, pending_reset_password_hash = :password
                    WHERE id = :id
                    """,
                    id=snapshot.id,
                    change=change,
                    operation=snapshot.operation_id,
                    password=password_hash,
                )

        # A retry may publish the same marker only after proving the reserved password.
        await publish_security_change(self.journal, snapshot.id, change, snapshot.applied_change_id)
        async with self.sessions.begin() as db:
            account = (await lock_accounts(db, snapshot.id)).get(snapshot.id)
            await revalidate_actor(db, guest)
            now = await self._check_token(db, account, snapshot, digest, admitted_at=admitted_at)
            if (
                account.pending_change_id != change
                or account.pending_reset_token_id != snapshot.operation_id
                or account.pending_reset_password_hash != password_hash
            ):
                raise IdentityError(*INVALID_TOKEN)
            await execute(
                db,
                "UPDATE account_tokens SET used_at = :now WHERE id = :id",
                id=snapshot.operation_id,
                now=now,
            )
            await revoke_token_operations(db, account.id, now)
            await execute(
                db,
                """
                UPDATE auth_sessions SET revoked_at = :now
                WHERE account_id = :id AND revoked_at IS NULL
                """,
                id=account.id,
                now=now,
            )
            await execute(
                db,
                """
                UPDATE accounts SET password_hash = :password, applied_change_id = :change,
                    pending_change_id = NULL, pending_reset_token_id = NULL,
                    pending_reset_password_hash = NULL, security_version = security_version + 1,
                    updated_at = :now
                WHERE id = :id
                """,
                id=account.id,
                password=password_hash,
                change=change,
                now=now,
            )
            await audit(db, "password_reset", "success", account.id, trace_id)

    async def _check_token(
        self,
        db: AsyncSession,
        account: RowMapping | None,
        snapshot: RowMapping,
        digest: bytes,
        *,
        admitted_at: datetime | None = None,
    ) -> datetime:
        operation = await one(
            db, "SELECT * FROM account_tokens WHERE id = :id FOR UPDATE", id=snapshot.operation_id
        )
        now = await server_time(db)
        # The deadline governs admission. Finalization still checks the exact token and reservation.
        checked_at = admitted_at if admitted_at is not None else now
        if (
            not eligible_recovery(account)
            or not current_operation(account, operation, checked_at, RESET_PURPOSE)
            or operation.token_hash is None
            or bytes(operation.token_hash) != digest
            or checked_at >= operation.expires_at
            or account.applied_change_id != snapshot.applied_change_id
            or account.password_hash != snapshot.password_hash
            or account.security_version != snapshot.security_version
        ):
            raise IdentityError(*INVALID_TOKEN)
        return now
