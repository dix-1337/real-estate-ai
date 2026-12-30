import asyncio
import json
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from alembic import command
from argon2 import PasswordHasher
from httpx import ASGITransport, AsyncClient

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import database_loop_factory
from real_estate_ai.main import create_app
from real_estate_ai.modules.identity import cli, registration, security
from real_estate_ai.modules.identity.repositories import execute, one, server_time
from real_estate_ai.modules.identity.security import HASHER, token_digest
from real_estate_ai.modules.identity.services import CLIENT_IDLE
from real_estate_ai.modules.identity.tasks import cleanup_expired

BASE = "http://127.0.0.1:3000"
PATH = "/api/v1/auth"
EMAIL = "identity-fixture@example.com"
PASSWORD = "  café violet trees  "
SYNTHETIC_OLD_HASHER = PasswordHasher(time_cost=2, memory_cost=19456, parallelism=1)
ORIGIN = {"Origin": BASE}


def run(coroutine):
    return asyncio.run(coroutine, loop_factory=database_loop_factory)


@pytest.fixture
def migrated(database, migration_config):
    command.upgrade(migration_config, "head")
    return database


def client(app, **kwargs):
    return AsyncClient(transport=ASGITransport(app=app, **kwargs), base_url=BASE)


async def guest(http):
    response = await http.post(PATH + "/bootstrap", json={}, headers=ORIGIN)
    assert response.status_code == 200
    assert response.json()["kind"] == "guest"
    return response.json()["csrf_token"]


async def login(http, csrf, password=PASSWORD, email=EMAIL):
    return await http.post(
        PATH + "/login",
        json={"email": email, "password": password},
        headers={**ORIGIN, "X-CSRF-Token": csrf},
    )


async def insert_account(sessions, password_hash, email=EMAIL):
    account = uuid4()
    async with sessions.begin() as db:
        await execute(
            db,
            """
            INSERT INTO accounts (id, email, password_hash, role, status, email_verified_at)
            VALUES (:id, :email, :password, 'client', 'active', clock_timestamp())
            """,
            id=account,
            email=email,
            password=password_hash,
        )
    return account


def test_rotation_revoke_expiry_and_fail_closed(migrated):
    async def exercise():
        app = create_app(migrated)
        second = create_app(migrated)
        async with (
            app.router.lifespan_context(app),
            second.router.lifespan_context(second),
            client(app) as first,
            client(second) as other,
        ):
            sessions = app.state.db_sessions
            weak_hash = SYNTHETIC_OLD_HASHER.hash(PASSWORD)
            account = await insert_account(sessions, weak_hash)
            for origin in ({}, {"Origin": "null"}, {"Origin": "http://example.invalid"}):
                result = await first.post(PATH + "/bootstrap", json={}, headers=origin)
                assert result.status_code == 403
                assert result.json()["code"] == "CSRF_FAILED"
            oversized = await first.post(
                PATH + "/bootstrap",
                content=b" " * (16 * 1024 + 1),
                headers={**ORIGIN, "Content-Type": "application/json"},
            )
            assert oversized.status_code == 413
            malformed = await first.post(
                PATH + "/login",
                json={"forged_actor": {"role": "admin"}, "password": PASSWORD},
                headers=ORIGIN,
            )
            assert malformed.status_code == 422
            assert PASSWORD not in malformed.text
            assert malformed.headers["cache-control"] == "private, no-store"
            guest_csrf = await guest(first)
            old_guest = first.cookies["rea_guest"]
            assert (await first.get(PATH + "/me")).status_code == 401
            assert (await first.post(PATH + "/logout", json={}, headers=ORIGIN)).status_code == 401
            assert (await login(first, "invalid-csrf")).status_code == 403
            signed = await login(first, guest_csrf, password=PASSWORD.replace("é", "e\u0301"))
            assert signed.status_code == 200
            assert signed.json()["account"]["id"] == str(account)
            assert signed.json()["csrf_token"] != guest_csrf
            first_token = first.cookies["rea_session"]
            assert first_token != old_guest and len(first_token) == 43
            async with sessions.begin() as db:
                row = await one(
                    db,
                    "SELECT password_hash, security_version FROM accounts WHERE id=:id",
                    id=account,
                )
                assert row.password_hash != weak_hash and row.security_version == 0
                assert not HASHER.check_needs_rehash(row.password_hash)
                assert await one(
                    db,
                    "SELECT id FROM guest_sessions "
                    "WHERE token_hash=:hash AND revoked_at IS NOT NULL",
                    hash=token_digest(old_guest),
                )
            other_csrf = await guest(other)
            other_login = await login(other, other_csrf)
            assert other_login.status_code == 200
            repeated = await login(first, signed.json()["csrf_token"])
            assert repeated.status_code == 200
            assert first.cookies["rea_session"] != first_token
            assert (await other.get(PATH + "/me")).status_code == 200
            denied = await other.get(PATH + "/me", headers={"Cookie": "rea_session=" + first_token})
            assert denied.status_code == 401

            csrf = repeated.json()["csrf_token"]
            rejected = await first.post(
                PATH + "/logout",
                json={},
                headers={**ORIGIN, "X-CSRF-Token": other_login.json()["csrf_token"]},
            )
            assert rejected.status_code == 403
            revoked = first.cookies["rea_session"]
            assert (
                await first.post(
                    PATH + "/logout", json={}, headers={**ORIGIN, "X-CSRF-Token": csrf}
                )
            ).status_code == 204
            assert (
                await other.get(
                    PATH + "/me",
                    headers={
                        "Cookie": "rea_session=" + revoked,
                    },
                )
            ).status_code == 401

            current = token_digest(other.cookies["rea_session"])
            async with sessions.begin() as db:
                now = await server_time(db)
                future = now + timedelta(seconds=2)
                await execute(
                    db,
                    "UPDATE auth_sessions SET last_seen_at=:t WHERE token_hash=:hash",
                    t=future,
                    hash=current,
                )
            assert (await other.get(PATH + "/me")).status_code == 200
            async with sessions.begin() as db:
                assert (
                    await one(
                        db,
                        "SELECT last_seen_at FROM auth_sessions WHERE token_hash=:hash",
                        hash=current,
                    )
                ).last_seen_at == future
                await execute(
                    db,
                    "UPDATE auth_sessions SET last_seen_at=:t WHERE token_hash=:hash",
                    t=now - CLIENT_IDLE,
                    hash=current,
                )
            assert (await other.get(PATH + "/me")).status_code == 401
            assert (await other.get(PATH + "/me")).status_code == 401
            invalid = other.cookies["rea_session"]
            context = await guest(other)
            assert other.cookies["rea_session"] == invalid
            assert (await other.get(PATH + "/me")).status_code == 401
            assert (await login(other, context)).status_code == 200
            assert other.cookies["rea_session"] != invalid
            async with sessions.begin() as db:
                await execute(
                    db,
                    "UPDATE accounts SET security_version=security_version+1, "
                    "role='agent' WHERE id=:id",
                    id=account,
                )
            assert (await other.get(PATH + "/me")).status_code == 401
            context = await guest(other)
            assert (await login(other, context)).status_code == 200
            async with sessions.begin() as db:
                await execute(
                    db,
                    "UPDATE accounts SET pending_change_id=:change WHERE id=:id",
                    id=account,
                    change=uuid4(),
                )
            assert (await other.get(PATH + "/me")).status_code == 401
            assert (
                await other.get(
                    PATH + "/me",
                    headers={
                        "Cookie": "rea_session=" + invalid,
                    },
                )
            ).status_code == 401

            await cleanup_expired(sessions)
            async with sessions.begin() as db:
                assert (
                    await one(
                        db, "SELECT id FROM auth_sessions WHERE token_hash=:hash", hash=current
                    )
                    is None
                )

    run(exercise())


def test_unpaired_surrogate_uses_dummy_kdf_for_any_account(migrated, monkeypatch):
    async def exercise():
        app = create_app(migrated)
        calls = []
        verify = security._verify

        def record(password_hash, password, *, rehash):
            calls.append((password_hash, rehash))
            return verify(password_hash, password, rehash=rehash)

        monkeypatch.setattr(security, "_verify", record)
        async with app.router.lifespan_context(app), client(app) as http:
            await insert_account(app.state.db_sessions, HASHER.hash(PASSWORD))
            csrf = await guest(http)
            replies = []
            for email in (EMAIL, "identity-absent@example.com"):
                replies.append(
                    await http.post(
                        PATH + "/login",
                        content=json.dumps({"email": email, "password": "\ud800" + PASSWORD}),
                        headers={
                            **ORIGIN,
                            "X-CSRF-Token": csrf,
                            "Content-Type": "application/json",
                        },
                    )
                )
            assert [reply.status_code for reply in replies] == [401, 401]
            for reply in replies:
                assert reply.json()["code"] == "INVALID_CREDENTIALS"
                assert not reply.headers.get_list("set-cookie")
                assert PASSWORD not in reply.text
            assert calls == [(app.state.identity.passwords._dummy, False)] * 2

    run(exercise())


def test_rate_limit_concurrency_and_rehash_race(migrated, monkeypatch):
    async def exercise():
        app = create_app(migrated)
        async with app.router.lifespan_context(app), client(app) as http:
            sessions = app.state.db_sessions
            old_hash = SYNTHETIC_OLD_HASHER.hash(PASSWORD)
            account = await insert_account(sessions, old_hash)
            csrf = await guest(http)
            email = "unknown-concurrent@example.com"
            failed = await asyncio.gather(
                *(
                    login(http, csrf, password="synthetic wrong password", email=email)
                    for _ in range(8)
                )
            )
            assert sorted(result.status_code for result in failed) == [401] * 5 + [429] * 3
            assert all(
                result.headers.get("retry-after", "").isdigit()
                for result in failed
                if result.status_code == 429
            )

            bad = await login(http, csrf, password="synthetic wrong password")
            assert bad.status_code == 401
            assert (
                bad.json()["code"] == next(r for r in failed if r.status_code == 401).json()["code"]
            )

            verified = asyncio.Event()
            continue_request = asyncio.Event()
            passwords = app.state.identity.passwords
            original_verify = passwords.verify

            async def paused_verify(*args):
                result = await original_verify(*args)
                verified.set()
                await continue_request.wait()
                return result

            monkeypatch.setattr(passwords, "verify", paused_verify)
            request = asyncio.create_task(login(http, csrf))
            try:
                await asyncio.wait_for(verified.wait(), 5)
                new_hash = HASHER.hash("new synthetic password phrase")
                async with sessions.begin() as db:
                    await execute(
                        db,
                        "UPDATE accounts SET password_hash=:hash, "
                        "security_version=security_version+1 WHERE id=:id",
                        hash=new_hash,
                        id=account,
                    )
            finally:
                continue_request.set()
            assert (await request).status_code == 401
            assert "rea_session" not in http.cookies
            async with sessions.begin() as db:
                assert (
                    await one(db, "SELECT password_hash FROM accounts WHERE id=:id", id=account)
                ).password_hash == new_hash
                assert (
                    await one(db, "SELECT count FROM rate_limits WHERE scope='login.peer'")
                ).count == 10

    run(exercise())


def test_db_unavailable_and_secure_cookie_attributes(migrated):
    async def exercise():
        offline = create_app(Settings(db_port=1))
        async with offline.router.lifespan_context(offline), client(offline) as http:
            result = await http.get(PATH + "/me")
            assert result.status_code == 503
            assert result.json()["code"] == "SERVICE_UNAVAILABLE"
        secure_base = "https://identity.example.com"
        secure = create_app(
            Settings.model_validate(
                {
                    **migrated.model_dump(),
                    "identity_secure": True,
                    "identity_origin": secure_base,
                    "identity_rate_key": "synthetic secure test rate key",
                }
            )
        )
        async with (
            secure.router.lifespan_context(secure),
            AsyncClient(
                transport=ASGITransport(app=secure),
                base_url=secure_base,
            ) as https,
        ):
            await insert_account(secure.state.db_sessions, HASHER.hash(PASSWORD))
            response = await https.post(
                PATH + "/bootstrap", json={}, headers={"Origin": secure_base}
            )
            assert response.status_code == 200
            cookie = response.headers["set-cookie"]
            assert cookie.startswith("__Host-guest=")
            assert all(attribute in cookie for attribute in ("Secure", "HttpOnly", "Path=/"))
            assert "SameSite=lax" in cookie and "Domain=" not in cookie
            response = await https.post(
                PATH + "/login",
                json={"email": EMAIL, "password": PASSWORD},
                headers={"Origin": secure_base, "X-CSRF-Token": response.json()["csrf_token"]},
            )
            assert response.status_code == 200
            auth, cleared_guest = response.headers.get_list("set-cookie")
            assert auth.startswith("__Host-session=")
            assert all(attribute in auth for attribute in ("Secure", "HttpOnly", "Path=/"))
            assert "SameSite=lax" in auth and "Domain=" not in auth
            assert cleared_guest.startswith("__Host-guest=") and "Max-Age=0" in cleared_guest

    run(exercise())


def test_first_admin_reserves_once_and_journal_failure_closes_access(
    migrated, monkeypatch, tmp_path
):
    async def exercise():
        app = create_app(migrated)
        async with app.router.lifespan_context(app), client(app) as http:
            sessions = app.state.db_sessions
            markers = []

            def publish(directory: Path, account, change):
                markers.append((directory, account, change))
                raise OSError("synthetic filesystem failure")

            monkeypatch.setattr(cli, "sync_directory", lambda path: None)
            monkeypatch.setattr(cli, "publish_first_marker", publish)
            with pytest.raises(OSError):
                await cli.first_admin(sessions, tmp_path, EMAIL, HASHER.hash(PASSWORD))
            with pytest.raises(cli.BootstrapConflict):
                await cli.first_admin(sessions, tmp_path, EMAIL, HASHER.hash(PASSWORD))
            assert len(markers) == 1
            async with sessions.begin() as db:
                account = await one(
                    db,
                    "SELECT id, pending_change_id, applied_change_id, status "
                    "FROM accounts WHERE email=:email",
                    email=EMAIL,
                )
                assert (account.id, account.pending_change_id) == markers[0][1:]
                assert account.status == "pending" and account.applied_change_id is None
            assert (await login(http, await guest(http))).status_code == 401

    run(exercise())


def test_first_admin_cli_records_confirmed_demo_consent(migrated, monkeypatch, tmp_path, capsys):
    settings = migrated.model_copy(update={"security_marker_dir": tmp_path})
    answers = iter([EMAIL, "yes", "other-admin@example.com", "yes"])
    monkeypatch.setattr(
        cli,
        "sys",
        SimpleNamespace(
            platform="linux",
            argv=["cli"],
            stdin=SimpleNamespace(isatty=lambda: True),
            stderr=cli.sys.stderr,
        ),
    )
    monkeypatch.setattr(Settings, "from_environment", lambda: settings)
    monkeypatch.setattr(cli, "sync_directory", lambda path: None)
    monkeypatch.setattr(cli, "publish_first_marker", lambda *args: None)
    monkeypatch.setattr(cli, "input", lambda message: next(answers), raising=False)
    monkeypatch.setattr(cli, "getpass", lambda prompt: PASSWORD)

    async def record():
        app = create_app(settings)
        async with app.router.lifespan_context(app), app.state.db_sessions() as db:
            row = await one(db, "SELECT * FROM accounts WHERE role='admin'")
            assert row.email == EMAIL and row.status == "active"
            assert row.consent_version == registration.CONSENT_VERSION
            assert row.consented_at is not None and row.consented_at <= row.email_verified_at
            assert (await one(db, "SELECT count(*) AS n FROM security_audit")).n == 1
            return row.id, row.consented_at

    assert cli.main() == 0
    assert registration.CONSENT_VERSION in capsys.readouterr().out
    initial = run(record())
    assert cli.main() == 0
    assert run(record()) == initial
