import hmac
import secrets
from dataclasses import dataclass
from datetime import timedelta
from http import HTTPStatus
from typing import Literal
from uuid import UUID, uuid4

from sqlalchemy import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .public import Actor, IdentityError
from .rate_limits import Bucket, RateLimits
from .repositories import audit, execute, one, server_time
from .schemas import AccountProfile, SessionContext
from .security import (
    KdfBusy,
    PasswordVerifier,
    decode_token,
    encode_token,
    normalize_password,
    token_digest,
)

GUEST_ABSOLUTE = timedelta(days=7)
GUEST_IDLE = timedelta(hours=24)
CLIENT_ABSOLUTE = timedelta(days=30)
CLIENT_IDLE = timedelta(days=7)
STAFF_ABSOLUTE = timedelta(hours=12)
STAFF_IDLE = timedelta(minutes=30)

SESSION_REQUIRED = (HTTPStatus.UNAUTHORIZED, "AUTH_REQUIRED")
INVALID_LOGIN = (HTTPStatus.UNAUTHORIZED, "INVALID_CREDENTIALS")
PendingProfile = Literal["password", "email", "either"]


@dataclass(frozen=True, slots=True)
class Cookies:
    auth: str | None
    guest: str | None


@dataclass(frozen=True, slots=True)
class CurrentSession:
    actor: Actor
    csrf: bytes
    account: RowMapping | None = None

    def profile(self) -> AccountProfile:
        assert self.account is not None
        return AccountProfile(
            **{
                name: self.account[name]
                for name in ("id", "email", "role", "first_name", "last_name", "phone")
            },
            email_verified=self.account.email_verified_at is not None,
        )

    def context(self) -> SessionContext:
        return SessionContext(
            kind=self.actor.kind,
            account=self.profile() if usable_account(self.account) else None,
            csrf_token=encode_token(self.csrf),
        )

    def require_csrf(self, supplied: str | None) -> None:
        decoded = decode_token(supplied)
        if decoded is None or not hmac.compare_digest(self.csrf, decoded):
            raise IdentityError(HTTPStatus.FORBIDDEN, "CSRF_FAILED")


@dataclass(frozen=True, slots=True)
class SessionResult:
    session: CurrentSession
    token: str | None = None
    max_age: int | None = None


def usable_account(account: RowMapping | None) -> bool:
    return bool(account and account.status == "active" and account.pending_change_id is None)


def lifetime(account: RowMapping | None) -> tuple[timedelta, timedelta]:
    if account is None:
        return GUEST_ABSOLUTE, GUEST_IDLE
    if account.role == "client":
        return CLIENT_ABSOLUTE, CLIENT_IDLE
    return STAFF_ABSOLUTE, STAFF_IDLE


async def account_for_token(db: AsyncSession, value: str | None) -> UUID | None:
    digest = token_digest(value)
    if digest is None:
        return None
    row = await one(
        db, "SELECT account_id FROM auth_sessions WHERE token_hash = :digest", digest=digest
    )
    return row.account_id if row is not None else None


async def lock_accounts(db: AsyncSession, *ids: UUID | None) -> dict[UUID, RowMapping]:
    accounts = {}
    for account_id in sorted({id_ for id_ in ids if id_ is not None}):
        row = await one(db, "SELECT * FROM accounts WHERE id = :id FOR UPDATE", id=account_id)
        if row is not None:
            accounts[account_id] = row
    return accounts


async def resolve_actor(
    db: AsyncSession,
    cookies: Cookies,
    *,
    accounts: dict[UUID, RowMapping] | None = None,
    touch: bool = True,
    pending_profile: PendingProfile | None = None,
) -> CurrentSession | None:
    authenticated = cookies.auth is not None
    digest = token_digest(cookies.auth if authenticated else cookies.guest)
    if digest is None:
        return None
    table = "auth_sessions" if authenticated else "guest_sessions"
    account = None
    restricted = False
    if authenticated:
        account_id = await account_for_token(db, cookies.auth)
        if accounts is None:
            accounts = await lock_accounts(db, account_id)
        account = accounts.get(account_id) if account_id is not None else None
        restricted = (
            pending_profile is not None
            and account is not None
            and account.status == "active"
            and account.pending_change_id is not None
            and account.pending_profile_session_id is not None
            and (
                pending_profile == "either"
                or (pending_profile == "password" and account.pending_password_hash is not None)
                or (pending_profile == "email" and account.pending_email_token_id is not None)
            )
        )
        if not usable_account(account) and not restricted:
            return None
    row = await one(
        db, f"SELECT * FROM {table} WHERE token_hash = :digest FOR UPDATE", digest=digest
    )
    if row is None or row.revoked_at is not None:
        return None
    now = await server_time(db)
    if now >= row.expires_at or now >= row.last_seen_at + lifetime(account)[1]:
        return None
    if account is not None and row.security_version != account.security_version:
        return None
    if restricted and row.id != account.pending_profile_session_id:
        return None
    if touch and not restricted:
        await execute(
            db,
            f"UPDATE {table} SET last_seen_at = greatest(last_seen_at, :now) WHERE id = :id",
            now=now,
            id=row.id,
        )
    actor = (
        Actor("account", account.id, row.id, account.role, account.security_version)
        if account
        else Actor("guest", row.id, row.id)
    )
    return CurrentSession(actor, bytes(row.csrf_token), account)


async def resolve_login_session(
    db: AsyncSession,
    cookies: Cookies,
    csrf: str | None,
    *,
    accounts: dict[UUID, RowMapping] | None = None,
) -> CurrentSession:
    current = await resolve_actor(db, cookies, accounts=accounts, touch=False)
    if current is None and cookies.auth is not None:
        # Bootstrap can establish a guest while a stale auth cookie remains in the browser.
        current = await resolve_actor(db, Cookies(None, cookies.guest), touch=False)
    if current is None:
        raise IdentityError(HTTPStatus.FORBIDDEN, "CSRF_FAILED")
    current.require_csrf(csrf)
    return current


async def require_guest(db: AsyncSession, cookies: Cookies, csrf: str | None) -> Actor:
    current = await resolve_login_session(db, cookies, csrf)
    if current.actor.kind != "guest":
        raise IdentityError(HTTPStatus.FORBIDDEN, "ACCESS_DENIED")
    return current.actor


async def revalidate_actor(db: AsyncSession, actor: Actor) -> None:
    """Check a server-derived actor under locks inside the caller's transaction."""
    account = None
    if actor.kind == "account":
        account = (await lock_accounts(db, actor.id)).get(actor.id)
        if (
            not usable_account(account)
            or account.role != actor.role
            or account.security_version != actor.security_version
        ):
            raise IdentityError(*SESSION_REQUIRED)
    table = "auth_sessions" if account else "guest_sessions"
    row = await one(db, f"SELECT * FROM {table} WHERE id = :id FOR UPDATE", id=actor.session_id)
    now = await server_time(db)
    if (
        row is None
        or row.revoked_at is not None
        or now >= row.expires_at
        or now >= row.last_seen_at + lifetime(account)[1]
        or (
            account
            and (row.account_id != actor.id or row.security_version != actor.security_version)
        )
        or (account is None and actor.id != row.id)
    ):
        raise IdentityError(*SESSION_REQUIRED)


async def create_session(db: AsyncSession, account: RowMapping | None = None) -> SessionResult:
    token = encode_token(secrets.token_bytes(32))
    csrf = secrets.token_bytes(32)
    session_id = uuid4()
    now = await server_time(db)
    ttl = lifetime(account)[0]
    params = dict(id=session_id, digest=token_digest(token), csrf=csrf, now=now, expires=now + ttl)
    if account is None:
        await execute(
            db,
            """
            INSERT INTO guest_sessions
                (id, token_hash, csrf_token, created_at, last_seen_at, expires_at)
            VALUES (:id, :digest, :csrf, :now, :now, :expires)
            """,
            **params,
        )
        actor = Actor("guest", session_id, session_id)
    else:
        await execute(
            db,
            """
            INSERT INTO auth_sessions
                (id, token_hash, csrf_token, created_at, last_seen_at, expires_at,
                 account_id, security_version)
            VALUES (:id, :digest, :csrf, :now, :now, :expires, :account_id, :version)
            """,
            **params,
            account_id=account.id,
            version=account.security_version,
        )
        actor = Actor("account", account.id, session_id, account.role, account.security_version)
    return SessionResult(CurrentSession(actor, csrf, account), token, int(ttl.total_seconds()))


async def revoke(db: AsyncSession, actor: Actor) -> None:
    table = "auth_sessions" if actor.kind == "account" else "guest_sessions"
    await execute(
        db, f"UPDATE {table} SET revoked_at = clock_timestamp() WHERE id = :id", id=actor.session_id
    )


class Identity:
    def __init__(
        self, sessions: async_sessionmaker[AsyncSession], passwords: PasswordVerifier, secret: str
    ):
        self.sessions = sessions
        self.passwords = passwords
        self.rate = RateLimits(sessions, secret)

    async def _ordinary_rate(self, peer: str) -> None:
        await self.rate.consume(Bucket("identity.peer", peer, 600, 60))

    async def _session_rate(self, current: CurrentSession) -> None:
        await self.rate.consume(Bucket("identity.session", str(current.actor.session_id), 120, 60))

    async def bootstrap(self, cookies: Cookies, peer: str) -> SessionResult:
        await self._ordinary_rate(peer)
        async with self.sessions.begin() as db:
            current = await self.browser_session(db, cookies, touch=False)
            if current is None:
                return await create_session(db)
        await self._session_rate(current)
        async with self.sessions.begin() as db:
            current = await self.browser_session(db, cookies, touch=True)
            if current is None:
                return await create_session(db)
            return SessionResult(current)

    @staticmethod
    async def browser_session(
        db: AsyncSession, cookies: Cookies, *, touch: bool
    ) -> CurrentSession | None:
        # A stale auth cookie survives bootstrap to avoid overwriting a concurrent login.
        # A reserved profile session still takes precedence but cannot perform business actions.
        current = await resolve_actor(db, cookies, touch=touch, pending_profile="either")
        if current is None and cookies.auth is not None:
            return await resolve_actor(db, Cookies(None, cookies.guest), touch=touch)
        return current

    async def me(self, cookies: Cookies, peer: str) -> AccountProfile:
        await self._ordinary_rate(peer)
        cookies = Cookies(cookies.auth, None)
        async with self.sessions.begin() as db:
            current = await resolve_actor(db, cookies, touch=False)
            if current is None:
                raise IdentityError(*SESSION_REQUIRED)
        await self._session_rate(current)
        async with self.sessions.begin() as db:
            current = await resolve_actor(db, cookies)
            if current is None:
                raise IdentityError(*SESSION_REQUIRED)
            return current.profile()

    async def logout(self, cookies: Cookies, peer: str, csrf: str | None) -> None:
        await self._ordinary_rate(peer)
        cookies = Cookies(cookies.auth, None)
        async with self.sessions.begin() as db:
            current = await resolve_actor(db, cookies, touch=False, pending_profile="either")
            if current is None:
                raise IdentityError(*SESSION_REQUIRED)
            current.require_csrf(csrf)
        await self._session_rate(current)
        async with self.sessions.begin() as db:
            locked = await resolve_actor(db, cookies, touch=False, pending_profile="either")
            if locked is None or locked.actor != current.actor:
                raise IdentityError(*SESSION_REQUIRED)
            locked.require_csrf(csrf)
            await revoke(db, locked.actor)

    async def login(
        self,
        cookies: Cookies,
        peer: str,
        email: str,
        password: str,
        csrf: str | None,
        trace_id: str,
    ) -> SessionResult:
        await self.rate.consume(Bucket("login.peer", peer, 50, 900))
        async with self.sessions.begin() as db:
            await resolve_login_session(db, cookies, csrf)
            snapshot = await one(db, "SELECT * FROM accounts WHERE email = :email", email=email)

        reservation = await self.rate.consume(Bucket("login.email", email, 5, 900))
        password = normalize_password(password)
        eligible = bool(
            snapshot
            and snapshot.password_hash is not None
            and snapshot.pending_change_id is None
            and snapshot.status in ("active", "pending", "blocked")
            and 15 <= len(password) <= 128
        )
        try:
            valid, replacement = await self.passwords.verify(
                snapshot.password_hash if eligible else None,
                password if eligible else "invalid input",
            )
        except KdfBusy:
            async with self.sessions.begin() as db:
                await self.rate.release(db, reservation)
            raise
        if not valid:
            async with self.sessions.begin() as db:
                await audit(db, "login", "failure", None, trace_id)
            raise IdentityError(*INVALID_LOGIN)

        assert snapshot is not None
        async with self.sessions.begin() as db:
            previous_id = await account_for_token(db, cookies.auth)
            accounts = await lock_accounts(db, snapshot.id, previous_id)
            account = accounts.get(snapshot.id)
            if (
                account is None
                or account.pending_change_id is not None
                or account.email != email
                or account.security_version != snapshot.security_version
                or account.password_hash != snapshot.password_hash
            ):
                raise IdentityError(*INVALID_LOGIN)
            current = await resolve_login_session(db, cookies, csrf, accounts=accounts)
            if account.status == "pending" and account.pending_expires_at > await server_time(db):
                raise IdentityError(HTTPStatus.FORBIDDEN, "EMAIL_NOT_VERIFIED")
            if account.status == "blocked":
                raise IdentityError(HTTPStatus.FORBIDDEN, "ACCOUNT_BLOCKED")
            if not usable_account(account):
                raise IdentityError(*INVALID_LOGIN)
            await revoke(db, current.actor)
            if current.actor.kind == "account" and cookies.guest is not None:
                guest = await resolve_actor(db, Cookies(None, cookies.guest), touch=False)
                if guest is not None:
                    await revoke(db, guest.actor)
            if replacement is not None:
                await execute(
                    db,
                    "UPDATE accounts SET password_hash = :new "
                    "WHERE id = :id AND password_hash = :previous",
                    new=replacement,
                    id=account.id,
                    previous=snapshot.password_hash,
                )
            result = await create_session(db, account)
            await self.rate.release(db, reservation)
            await audit(db, "login", "success", account.id, trace_id)
            return result
