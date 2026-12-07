import asyncio
import logging
import re
from datetime import timedelta
from email import policy
from email.parser import BytesParser
from http import HTTPStatus
from uuid import UUID, uuid4

from test_identity_postgres import ORIGIN, PATH, client, guest, insert_account, login, run
from test_registration import fetch, post

from real_estate_ai.infrastructure.email import Delivery
from real_estate_ai.main import create_app
from real_estate_ai.modules.identity import markers, recovery, verification_mail
from real_estate_ai.modules.identity.public import IdentityError
from real_estate_ai.modules.identity.repositories import execute, one, server_time
from real_estate_ai.modules.identity.security import HASHER, encode_token, token_digest
from real_estate_ai.modules.identity.tasks import cleanup_expired

EMAIL = "recovery@example.com"
OLD_PASSWORD = "synthetic initials under snow"
NEW_PASSWORD = "  cafe\u0301 meadow under snow  "
OTHER_PASSWORD = "competing synthetic password"
INVALID_TOKEN = "INVALID_OR_EXPIRED_TOKEN"


async def setup_account(app, email=EMAIL):
    account = await insert_account(app.state.db_sessions, HASHER.hash(OLD_PASSWORD), email)
    change = uuid4()
    markers.publish_marker(app.state.settings.security_marker_dir, account, change, None)
    async with app.state.db_sessions.begin() as db:
        await execute(
            db,
            "UPDATE accounts SET applied_change_id = :change WHERE id = :id",
            change=change,
            id=account,
        )
    return account, change


async def reset(http, csrf, token, password=NEW_PASSWORD):
    return await post(http, "/reset-password", csrf, {"token": token, "new_password": password})


async def request_link(http, csrf, email=EMAIL):
    return await post(http, "/forgot-password", csrf, {"email": email})


def capture_mail(monkeypatch, origin):
    tokens = []

    def send(host, port, sender, recipient, message):
        parsed = BytesParser(policy=policy.default).parsebytes(message)
        assert parsed["To"] == EMAIL == recipient
        content = parsed.get_content()
        match = re.search(re.escape(origin) + r"/reset-password#([A-Za-z0-9_-]{43})", content)
        assert match is not None
        assert OLD_PASSWORD not in content
        tokens.append(match[1])
        return Delivery.SENT

    monkeypatch.setattr(verification_mail, "send_local_email", send)
    return tokens


async def deliver(app, worker):
    job = await fetch(app.state.queue, worker)
    assert job.task_name == "identity.recovery_mail"
    assert set(job.task_kwargs) == {"operation_id", "deadline"}
    operation = UUID(job.task_kwargs["operation_id"])
    await verification_mail.deliver(
        app.state.db_sessions, app.state.settings, job, operation, verification_mail.RESET_PURPOSE
    )
    return operation


def test_recovery_delivers_only_to_active_and_two_parallel_resets_have_one_effect(
    identity_mail_settings, monkeypatch, caplog
):
    caplog.set_level(logging.INFO, logger="real_estate_ai")
    tokens = capture_mail(monkeypatch, identity_mail_settings.identity_origin)

    async def exercise():
        app = create_app(identity_mail_settings)
        async with (
            app.router.lifespan_context(app),
            app.state.queue.open_async(),
            client(app) as first,
            client(app) as second,
            client(app) as device_one,
            client(app) as device_two,
        ):
            account, original_change = await setup_account(app)
            sessions = app.state.db_sessions
            worker = await app.state.queue.job_manager.register_worker()
            csrf, csrf_other = await asyncio.gather(guest(first), guest(second))
            for http in (device_one, device_two):
                assert (
                    await login(http, await guest(http), OLD_PASSWORD, EMAIL)
                ).status_code == 200

            blocked = "blocked-recovery@example.com"
            pending = "pending-recovery@example.com"
            async with sessions.begin() as db:
                await execute(
                    db,
                    """
                    INSERT INTO accounts (id, email, password_hash, role, status,
                        applied_change_id, pending_expires_at)
                    VALUES
                        (:blocked, :blocked_email, :password, 'client', 'blocked', :marker, NULL),
                        (:pending, :pending_email, :password, 'client', 'pending', :marker,
                            clock_timestamp() + interval '1 day')
                    """,
                    blocked=uuid4(),
                    pending=uuid4(),
                    blocked_email=blocked,
                    pending_email=pending,
                    marker=uuid4(),
                    password=HASHER.hash(OLD_PASSWORD),
                )
            for email in (EMAIL, blocked, pending, "missing@example.com"):
                reply = await request_link(first, csrf, email)
                assert reply.status_code == 202 and reply.json() == {"accepted": True}
            assert (
                await first.post(PATH + "/forgot-password", json={"email": EMAIL})
            ).status_code == 403
            assert (await request_link(first, "wrong-csrf")).json()["code"] == "CSRF_FAILED"
            authenticated = await device_one.post(PATH + "/bootstrap", json={}, headers=ORIGIN)
            assert (
                await request_link(device_one, authenticated.json()["csrf_token"])
            ).status_code == 403
            async with sessions.begin() as db:
                assert (await one(db, "SELECT count(*) AS total FROM account_tokens")).total == 1

            old_operation = await deliver(app, worker)
            old_link = tokens[-1]

            enqueue = recovery.enqueue_in_transaction

            async def fail_enqueue(*args, **kwargs):
                await enqueue(*args, **kwargs)
                raise RuntimeError(f"Synthetic queue error containing {EMAIL}")

            with monkeypatch.context() as fault:
                fault.setattr(recovery, "enqueue_in_transaction", fail_enqueue)
                failed = await request_link(first, csrf)
                missing = await request_link(first, csrf, "unknown@example.com")
                assert failed.status_code == missing.status_code == 202
                assert failed.json() == missing.json() == {"accepted": True}
                assert failed.headers["x-trace-id"] in caplog.text
                assert "Password recovery enqueue failed" in caplog.text
                assert EMAIL not in caplog.text
            async with sessions.begin() as db:
                saved = await one(
                    db, "SELECT * FROM account_tokens WHERE id = :id", id=old_operation
                )
                assert saved.revoked_at is None and saved.token_hash == token_digest(old_link)
                assert (await one(db, "SELECT count(*) AS total FROM account_tokens")).total == 1
                assert (
                    await one(db, "SELECT count(*) AS total FROM procrastinate_jobs")
                ).total == 1

            assert (await request_link(first, csrf, EMAIL.upper())).status_code == 202
            operation = await deliver(app, worker)
            token = tokens[-1]
            assert token != old_link
            async with sessions.begin() as db:
                saved = await one(db, "SELECT * FROM account_tokens WHERE id = :id", id=operation)
                assert saved.token_hash == token_digest(token)
                assert saved.expires_at == saved.operation_expires_at
                assert saved.expires_at - saved.created_at == timedelta(minutes=30)
                assert (
                    await one(
                        db, "SELECT revoked_at FROM account_tokens WHERE id = :id", id=old_operation
                    )
                ).revoked_at is not None

                now = await server_time(db)
                wrong_purpose = encode_token(bytes(range(32)))
                await execute(
                    db,
                    """
                    INSERT INTO account_tokens (id, account_id, purpose, security_version,
                        token_hash, created_at, issued_at, expires_at, operation_expires_at)
                    VALUES (:id, :account, 'staff_invitation', 0, :hash, :now, :now, :end, :end)
                    """,
                    id=uuid4(),
                    account=account,
                    hash=token_digest(wrong_purpose),
                    now=now,
                    end=now + timedelta(minutes=10),
                )

            for invalid in (old_link, wrong_purpose, "malformed"):
                assert (await reset(first, csrf, invalid)).json()["code"] == INVALID_TOKEN
            for weak in ("too short", "x" * 513):
                assert (await reset(first, csrf, token, weak)).status_code == 422
            assert (await reset(first, csrf, token, OLD_PASSWORD)).json()["code"] == "WEAK_PASSWORD"

            barrier = asyncio.Barrier(2)
            passwords = app.state.identity.passwords
            original_hash = passwords.hash

            async def concurrent_hash(value):
                await asyncio.wait_for(barrier.wait(), 10)
                return await original_hash(value)

            monkeypatch.setattr(passwords, "hash", concurrent_hash)
            results = await asyncio.gather(
                reset(first, csrf, token), reset(second, csrf_other, token, OTHER_PASSWORD)
            )
            assert sorted(result.status_code for result in results) == [204, 422]
            loser = next(result for result in results if result.status_code == 422)
            assert loser.json()["code"] == INVALID_TOKEN
            assert (await reset(first, csrf, token)).json()["code"] == INVALID_TOKEN
            for http in (device_one, device_two, first):
                assert (await http.get(PATH + "/me")).status_code == 401
            assert (await login(first, csrf, OLD_PASSWORD, EMAIL)).status_code == 401
            winner = NEW_PASSWORD if results[0].status_code == 204 else OTHER_PASSWORD
            assert (await login(first, csrf, winner, EMAIL)).status_code == 200

            async with sessions.begin() as db:
                info = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account)
                assert info.applied_change_id != original_change and info.security_version == 1
                assert info.pending_change_id is info.pending_reset_password_hash is None
                assert (
                    await one(
                        db,
                        "SELECT count(*) AS total FROM auth_sessions WHERE "
                        "account_id = :id AND revoked_at IS NOT NULL",
                        id=account,
                    )
                ).total == 2
                assert (
                    await one(
                        db,
                        "SELECT count(*) AS total FROM security_audit WHERE "
                        "actor_account_id = :id AND action = 'password_reset'",
                        id=account,
                    )
                ).total == 1
                assert (
                    await one(db, "SELECT used_at FROM account_tokens WHERE id = :id", id=operation)
                ).used_at is not None
                assert (
                    await one(
                        db,
                        "SELECT revoked_at FROM account_tokens WHERE account_id = :id "
                        "AND purpose = 'staff_invitation'",
                        id=account,
                    )
                ).revoked_at is not None

    run(exercise())
    assert len(tokens) == 2
    assert '"event": "http_request_completed"' in caplog.text
    assert not any(token in caplog.text for token in tokens)
    assert OLD_PASSWORD not in caplog.text and NEW_PASSWORD not in caplog.text


def test_reset_rollback_preserves_token_and_binds_retry_to_original_password(
    identity_mail_settings, monkeypatch
):
    tokens = capture_mail(monkeypatch, identity_mail_settings.identity_origin)

    async def exercise():
        app = create_app(identity_mail_settings)
        async with (
            app.router.lifespan_context(app),
            app.state.queue.open_async(),
            client(app) as http,
        ):
            account, original_change = await setup_account(app)
            sessions = app.state.db_sessions
            csrf = await guest(http)
            assert (await request_link(http, csrf)).status_code == 202
            operation = await deliver(app, await app.state.queue.job_manager.register_worker())
            token = tokens[0]
            publish, audit = recovery.publish_security_change, recovery.audit

            async def fail_publish(*args):
                raise IdentityError(HTTPStatus.SERVICE_UNAVAILABLE, "SERVICE_UNAVAILABLE")

            async def fail_audit(*args):
                raise IdentityError(HTTPStatus.SERVICE_UNAVAILABLE, "SERVICE_UNAVAILABLE")

            monkeypatch.setattr(recovery, "publish_security_change", fail_publish)
            assert (await reset(http, csrf, token)).status_code == 503
            async with sessions.begin() as db:
                reserved = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account)
                assert reserved.pending_reset_token_id == operation
                assert reserved.applied_change_id == original_change
                assert reserved.pending_change_id != original_change

            monkeypatch.setattr(recovery, "publish_security_change", publish)
            monkeypatch.setattr(recovery, "audit", fail_audit)
            assert (await reset(http, csrf, token)).status_code == 503
            assert (await request_link(http, csrf)).status_code == 202
            assert (await reset(http, csrf, token, OTHER_PASSWORD)).json()["code"] == INVALID_TOKEN
            assert (await login(http, csrf, OLD_PASSWORD, EMAIL)).status_code == 401
            async with sessions.begin() as db:
                saved = await one(
                    db,
                    "SELECT used_at, revoked_at FROM account_tokens WHERE id = :id",
                    id=operation,
                )
                assert saved.used_at is saved.revoked_at is None
                assert (await one(db, "SELECT count(*) AS total FROM account_tokens")).total == 1
                after_rollback = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account)
                assert after_rollback.pending_change_id == reserved.pending_change_id
                assert after_rollback.applied_change_id == original_change
                assert after_rollback.password_hash == reserved.password_hash

            monkeypatch.setattr(recovery, "audit", audit)
            assert (await reset(http, csrf, token, "  café meadow under snow  ")).status_code == 204
            assert (await login(http, csrf, NEW_PASSWORD, EMAIL)).status_code == 200

    run(exercise())


def test_reset_finishes_when_token_expires_after_reservation(identity_mail_settings, monkeypatch):
    tokens = capture_mail(monkeypatch, identity_mail_settings.identity_origin)

    async def exercise():
        app = create_app(identity_mail_settings)
        async with (
            app.router.lifespan_context(app),
            app.state.queue.open_async(),
            client(app) as http,
        ):
            account, original_change = await setup_account(app)
            csrf = await guest(http)
            assert (await request_link(http, csrf)).status_code == 202
            operation = await deliver(app, await app.state.queue.job_manager.register_worker())
            sessions = app.state.db_sessions
            publish = recovery.publish_security_change

            async def expire_after_reservation(*args):
                async with sessions.begin() as db:
                    await execute(
                        db,
                        """
                        UPDATE account_tokens SET expires_at = statement_timestamp(),
                            operation_expires_at = statement_timestamp() WHERE id = :id
                        """,
                        id=operation,
                    )
                assert (await reset(http, csrf, tokens[0])).json()["code"] == INVALID_TOKEN
                await cleanup_expired(sessions)
                await publish(*args)

            monkeypatch.setattr(recovery, "publish_security_change", expire_after_reservation)
            assert (await reset(http, csrf, tokens[0])).status_code == 204
            assert (await reset(http, csrf, tokens[0])).json()["code"] == INVALID_TOKEN
            assert (await login(http, csrf, NEW_PASSWORD, EMAIL)).status_code == 200
            async with sessions.begin() as db:
                state = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account)
                assert (
                    state.pending_change_id is None and state.applied_change_id != original_change
                )
                assert state.security_version == 1
                used = await one(
                    db, "SELECT used_at FROM account_tokens WHERE id = :id", id=operation
                )
                assert used.used_at is not None
            await cleanup_expired(sessions)
            async with sessions.begin() as db:
                assert (
                    await one(db, "SELECT id FROM account_tokens WHERE id = :id", id=operation)
                    is None
                )

    run(exercise())


def test_unsupported_journal_refuses_reset_before_reservation(identity_mail_settings, monkeypatch):
    tokens = capture_mail(monkeypatch, identity_mail_settings.identity_origin)

    async def exercise():
        app = create_app(identity_mail_settings)
        async with (
            app.router.lifespan_context(app),
            app.state.queue.open_async(),
            client(app) as http,
        ):
            account, original_change = await setup_account(app)
            csrf = await guest(http)
            assert (await request_link(http, csrf)).status_code == 202
            operation = await deliver(app, await app.state.queue.job_manager.register_worker())

            with monkeypatch.context() as unsupported:
                unsupported.delattr(markers.os, "O_DIRECTORY", raising=False)
                unsupported.setattr(
                    recovery, "check_marker_directory", markers.check_marker_directory
                )
                assert (await reset(http, csrf, tokens[0])).status_code == 503

            async with app.state.db_sessions.begin() as db:
                state = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account)
                assert (
                    state.pending_change_id is None and state.applied_change_id == original_change
                )
                assert state.security_version == 0
                saved = await one(
                    db, "SELECT used_at FROM account_tokens WHERE id = :id", id=operation
                )
                assert saved.used_at is None
            assert (await login(http, csrf, OLD_PASSWORD, EMAIL)).status_code == 200

    run(exercise())


def test_recovery_expiry_and_independent_rate_limits(identity_mail_settings, monkeypatch):
    tokens = capture_mail(monkeypatch, identity_mail_settings.identity_origin)

    async def exercise():
        app = create_app(identity_mail_settings)
        async with (
            app.router.lifespan_context(app),
            app.state.queue.open_async(),
            client(app) as http,
            client(app, client=("127.0.0.2", 20000)) as other_peer,
        ):
            await setup_account(app)
            csrf, csrf_other = await asyncio.gather(guest(http), guest(other_peer))
            email = "missing-rate@example.com"
            assert all(
                reply.status_code == 202
                for reply in await asyncio.gather(
                    *(request_link(http, csrf, email) for _ in range(3))
                )
            )
            limited = await request_link(other_peer, csrf_other, email.upper())
            assert limited.status_code == 429 and int(limited.headers["retry-after"]) > 0
            for index in range(26):
                assert (
                    await request_link(http, csrf, f"missing-{index}@example.com")
                ).status_code == 202
            assert (await request_link(http, csrf, "another@example.com")).status_code == 202
            assert (await request_link(http, csrf)).status_code == 429
            assert (await request_link(other_peer, csrf_other)).status_code == 202

            operation = await deliver(app, await app.state.queue.job_manager.register_worker())
            async with app.state.db_sessions.begin() as db:
                await execute(
                    db,
                    """
                    UPDATE account_tokens SET issued_at = clock_timestamp() - interval '31 minutes',
                        expires_at = clock_timestamp() - interval '1 minute' WHERE id = :id
                    """,
                    id=operation,
                )
            for http_client, csrf_value in ((http, csrf), (other_peer, csrf_other)):
                for _ in range(5):
                    assert (await reset(http_client, csrf_value, tokens[0])).json()[
                        "code"
                    ] == INVALID_TOKEN
            assert (await reset(other_peer, csrf_other, tokens[0])).status_code == 429

            for _ in range(10):
                assert (await reset(http, csrf, "unknown")).json()["code"] == INVALID_TOKEN
            assert (await reset(http, csrf, "another-unknown")).status_code == 429
            for _ in range(34):
                await reset(http, csrf, "unknown")
            async with client(app) as same_peer:
                limited = await reset(same_peer, await guest(same_peer), "unknown")
                assert limited.status_code == 429 and int(limited.headers["retry-after"]) > 0
            assert (await reset(other_peer, csrf_other, "unknown")).json()["code"] == INVALID_TOKEN

    run(exercise())
