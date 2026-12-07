import asyncio
from dataclasses import replace
from datetime import datetime
from http import HTTPStatus
from pathlib import Path
from typing import Literal
from uuid import UUID, uuid4

from procrastinate.tasks import Task
from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from real_estate_ai.infrastructure.queue import enqueue_in_transaction

from .markers import check_marker_directory, publish_security_change
from .public import IdentityError
from .rate_limits import Bucket
from .recovery import INVALID_TOKEN
from .repositories import audit, email_claimed, execute, lock_email, one, server_time
from .schemas import AccountProfile, ProfilePatch
from .security import new_password, normalize_password, token_digest
from .services import (
    INVALID_LOGIN,
    SESSION_REQUIRED,
    Cookies,
    CurrentSession,
    Identity,
    account_for_token,
    lock_accounts,
    resolve_actor,
)
from .verification_mail import (
    EMAIL_CHANGE_PURPOSE,
    VERIFY_TTL,
    current_operation,
    insert_token_operation,
    revoke_token_operations,
)

EMAIL_UNAVAILABLE = (HTTPStatus.CONFLICT, "EMAIL_UNAVAILABLE")
UNAVAILABLE = (HTTPStatus.SERVICE_UNAVAILABLE, "SERVICE_UNAVAILABLE")
ProfileChange = Literal["password", "email"]


async def require_profile_session(
    db: AsyncSession, cookies: Cookies, csrf: str | None, retry: ProfileChange | None = None
) -> CurrentSession:
    cookies = Cookies(cookies.auth, None)
    if retry is None:
        current = await resolve_actor(db, cookies)
    else:
        account_id = await account_for_token(db, cookies.auth)
        accounts = await lock_accounts(db, account_id)
        account = accounts.get(account_id)
        pending = None
        if account is not None and (
            (retry == "password" and account.pending_password_hash is not None)
            or (retry == "email" and account.pending_email_token_id is not None)
        ):
            pending = account.pending_change_id
        current = await resolve_actor(
            db, cookies, accounts=accounts, pending_profile_change=pending
        )
    if current is None or current.account is None:
        raise IdentityError(*SESSION_REQUIRED)
    current.require_csrf(csrf)
    return current


def check_snapshot(before: CurrentSession, after: CurrentSession) -> None:
    if (
        before.actor != after.actor
        or before.account.password_hash != after.account.password_hash
        or before.account.applied_change_id != after.account.applied_change_id
        or before.account.pending_change_id != after.account.pending_change_id
    ):
        raise IdentityError(*SESSION_REQUIRED)


async def enqueue_mail(db: AsyncSession, task: Task, operation: UUID, deadline: datetime) -> None:
    try:
        await enqueue_in_transaction(
            db, task, operation_id=str(operation), deadline=deadline.isoformat()
        )
    except Exception as error:
        raise IdentityError(*UNAVAILABLE) from error


class Profile:
    def __init__(self, identity: Identity, mail: Task, notice: Task, journal: Path):
        self.identity = identity
        self.sessions = identity.sessions
        self.mail = mail
        self.notice = notice
        self.journal = journal

    async def patch(
        self, cookies: Cookies, csrf: str | None, peer: str, patch: ProfilePatch
    ) -> AccountProfile:
        await self.identity.rate.consume(Bucket("identity.peer", peer, 600, 60))
        async with self.sessions.begin() as db:
            snapshot = await require_profile_session(db, cookies, csrf)
        await self.identity.rate.consume(
            Bucket("identity.session", str(snapshot.actor.session_id), 120, 60)
        )
        async with self.sessions.begin() as db:
            current = await require_profile_session(db, cookies, csrf)
            values = patch.model_dump(exclude_unset=True)
            if not values:
                return current.profile()
            updated = await one(
                db,
                """
                UPDATE accounts SET first_name = :first_name, last_name = :last_name,
                    phone = :phone, updated_at = clock_timestamp()
                WHERE id = :id RETURNING *
                """,
                id=current.actor.id,
                **{
                    name: values.get(name, current.account[name])
                    for name in ("first_name", "last_name", "phone")
                },
            )
            return replace(current, account=updated).profile()

    async def _reauthenticate(
        self,
        cookies: Cookies,
        csrf: str | None,
        peer: str,
        password: str,
        *,
        retry: ProfileChange | None = None,
    ) -> CurrentSession:
        await self.identity.rate.consume(Bucket("reauth.peer", peer, 50, 900))
        async with self.sessions.begin() as db:
            snapshot = await require_profile_session(db, cookies, csrf, retry)
        await self.identity.rate.consume(Bucket("reauth.account", str(snapshot.actor.id), 10, 900))
        valid, _ = await self.identity.passwords.verify(
            snapshot.account.password_hash, normalize_password(password)
        )
        if not valid:
            raise IdentityError(*INVALID_LOGIN)
        return snapshot

    async def _check_journal(self) -> None:
        try:
            await asyncio.to_thread(check_marker_directory, self.journal)
        except OSError as error:
            raise IdentityError(*UNAVAILABLE) from error

    async def change_password(
        self,
        cookies: Cookies,
        csrf: str | None,
        peer: str,
        current_password: str,
        password: str,
        trace_id: str,
    ) -> None:
        snapshot = await self._reauthenticate(
            cookies, csrf, peer, current_password, retry="password"
        )
        account = snapshot.account
        try:
            password = new_password(password)
            if password == normalize_password(current_password):
                raise ValueError("Password unchanged")
        except ValueError as error:
            raise IdentityError(HTTPStatus.UNPROCESSABLE_CONTENT, "WEAK_PASSWORD") from error
        password_hash = account.pending_password_hash
        if password_hash is None:
            password_hash = await self.identity.passwords.hash(password)
        else:
            valid, _ = await self.identity.passwords.verify(password_hash, password)
            if not valid:
                raise IdentityError(HTTPStatus.CONFLICT, "STATE_CONFLICT")
        await self._check_journal()

        async with self.sessions.begin() as db:
            current = await require_profile_session(db, cookies, csrf, "password")
            check_snapshot(snapshot, current)
            change = account.pending_change_id
            if change is None:
                change = uuid4()
                await execute(
                    db,
                    """
                    UPDATE accounts SET pending_change_id = :change,
                        pending_profile_session_id = :session, pending_password_hash = :password
                    WHERE id = :id
                    """,
                    id=account.id,
                    change=change,
                    session=current.actor.session_id,
                    password=password_hash,
                )

        await publish_security_change(self.journal, account.id, change, account.applied_change_id)
        async with self.sessions.begin() as db:
            current = await require_profile_session(db, cookies, csrf, "password")
            if (
                current.account.pending_change_id != change
                or current.account.pending_password_hash != password_hash
            ):
                raise IdentityError(HTTPStatus.CONFLICT, "STATE_CONFLICT")
            await execute(
                db,
                "UPDATE accounts SET password_hash = :password WHERE id = :id",
                id=account.id,
                password=password_hash,
            )
            await self._finish(db, account.id, change, "password_changed", trace_id)

    async def request_email(
        self, cookies: Cookies, csrf: str | None, peer: str, current_password: str, email: str
    ) -> None:
        await self.identity.rate.consume(Bucket("email-change.peer", peer, 30, 3600))
        snapshot = await self._reauthenticate(cookies, csrf, peer, current_password)
        await self.identity.rate.consume(
            Bucket("email-change.account", str(snapshot.actor.id), 3, 3600)
        )
        async with self.sessions.begin() as db:
            current = await require_profile_session(db, cookies, csrf)
            check_snapshot(snapshot, current)
            if await email_claimed(db, email):
                raise IdentityError(*EMAIL_UNAVAILABLE)
            now = await server_time(db)
            deadline = now + VERIFY_TTL
            await revoke_token_operations(db, current.actor.id, now, purpose=EMAIL_CHANGE_PURPOSE)
            operation = await insert_token_operation(
                db, current.account, EMAIL_CHANGE_PURPOSE, now, deadline, target_email=email
            )
            await enqueue_mail(db, self.mail, operation, deadline)

    async def confirm_email(
        self, cookies: Cookies, csrf: str | None, peer: str, token: str, trace_id: str
    ) -> None:
        await self.identity.rate.consume(Bucket("email-confirm.peer", peer, 50, 900))
        async with self.sessions.begin() as db:
            snapshot = await require_profile_session(db, cookies, csrf, "email")
        account = snapshot.account
        await self.identity.rate.consume(Bucket("email-confirm.account", str(account.id), 10, 900))
        digest = token_digest(token)
        if digest is None:
            raise IdentityError(*INVALID_TOKEN)
        await self._check_journal()

        async with self.sessions.begin() as db:
            current = await require_profile_session(db, cookies, csrf, "email")
            check_snapshot(snapshot, current)
            operation = await self._email_token(db, current.account, digest)
            # Recheck the token after waiting for the address claim lock.
            await lock_email(db, operation.target_email)
            admitted_at = await server_time(db)
            self._check_email_token(current.account, operation, admitted_at)
            change = account.pending_change_id
            if change is None:
                if await email_claimed(db, operation.target_email):
                    raise IdentityError(*EMAIL_UNAVAILABLE)
                change = uuid4()
                await execute(
                    db,
                    """
                    UPDATE accounts SET pending_change_id = :change,
                        pending_profile_session_id = :session, pending_email_token_id = :operation,
                        pending_email = :email WHERE id = :id
                    """,
                    id=account.id,
                    change=change,
                    session=current.actor.session_id,
                    operation=operation.id,
                    email=operation.target_email,
                )

        await publish_security_change(self.journal, account.id, change, account.applied_change_id)
        async with self.sessions.begin() as db:
            current = await require_profile_session(db, cookies, csrf, "email")
            if current.account.pending_change_id != change:
                raise IdentityError(*INVALID_TOKEN)
            token_row = await self._email_token(
                db, current.account, digest, admitted_at=admitted_at
            )
            if token_row.id != operation.id or token_row.target_email != operation.target_email:
                raise IdentityError(*INVALID_TOKEN)
            now = await server_time(db)
            await execute(
                db,
                "UPDATE account_tokens SET used_at = :now WHERE id = :id",
                id=operation.id,
                now=now,
            )
            await execute(
                db,
                "UPDATE accounts SET email = :email, email_verified_at = :now WHERE id = :id",
                id=account.id,
                email=operation.target_email,
                now=now,
            )
            deadline = now + VERIFY_TTL
            await execute(
                db,
                """
                INSERT INTO email_change_notices (id, account_id, recipient, expires_at)
                VALUES (:id, :account, :recipient, :deadline)
                """,
                id=change,
                account=account.id,
                recipient=account.email,
                deadline=deadline,
            )
            await enqueue_mail(db, self.notice, change, deadline)
            await self._finish(db, account.id, change, "email_changed", trace_id)

    async def _email_token(
        self,
        db: AsyncSession,
        account: RowMapping,
        digest: bytes,
        *,
        admitted_at: datetime | None = None,
    ) -> RowMapping:
        operation = await one(
            db,
            """
            SELECT * FROM account_tokens WHERE account_id = :id AND token_hash = :digest FOR UPDATE
            """,
            id=account.id,
            digest=digest,
        )
        self._check_email_token(account, operation, admitted_at or await server_time(db))
        return operation

    @staticmethod
    def _check_email_token(
        account: RowMapping, operation: RowMapping | None, checked_at: datetime
    ) -> None:
        if (
            not current_operation(account, operation, checked_at, EMAIL_CHANGE_PURPOSE)
            or operation.expires_at is None
            or checked_at >= operation.expires_at
            or (
                account.pending_change_id is not None
                and (
                    account.pending_email_token_id != operation.id
                    or account.pending_email != operation.target_email
                )
            )
        ):
            raise IdentityError(*INVALID_TOKEN)

    @staticmethod
    async def _finish(
        db: AsyncSession, account_id: UUID, change: UUID, action: str, trace_id: str
    ) -> None:
        now = await server_time(db)
        await revoke_token_operations(db, account_id, now)
        await execute(
            db,
            """
            UPDATE auth_sessions SET revoked_at = :now
            WHERE account_id = :id AND revoked_at IS NULL
            """,
            id=account_id,
            now=now,
        )
        await execute(
            db,
            """
            UPDATE accounts SET applied_change_id = :change, pending_change_id = NULL,
                pending_profile_session_id = NULL, pending_password_hash = NULL,
                pending_email_token_id = NULL, pending_email = NULL,
                security_version = security_version + 1, updated_at = :now
            WHERE id = :id
            """,
            id=account_id,
            change=change,
            now=now,
        )
        await audit(db, action, "success", account_id, trace_id)
