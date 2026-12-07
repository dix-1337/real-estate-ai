import asyncio
import os
import re
from datetime import timedelta
from email import policy
from email.parser import BytesParser
from http import HTTPStatus
from pathlib import Path
from threading import Event
from uuid import UUID

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from procrastinate.jobs import Status
from sqlalchemy.exc import OperationalError
from test_identity_postgres import ORIGIN, PATH, client, guest, insert_account, login, run

from real_estate_ai.infrastructure.email import Delivery
from real_estate_ai.infrastructure.queue import recover_stalled_jobs
from real_estate_ai.main import create_app
from real_estate_ai.modules.identity import registration, verification_mail
from real_estate_ai.modules.identity.public import IdentityError
from real_estate_ai.modules.identity.repositories import execute, one, server_time
from real_estate_ai.modules.identity.security import HASHER, token_digest
from real_estate_ai.modules.identity.tasks import cleanup_expired

EMAIL = "registration-fixture@example.com"
PASSWORD = "  café violet trees  "
BODY = {
    "email": EMAIL,
    "password": PASSWORD,
    "consent_version": registration.CONSENT_VERSION,
    "consent_accepted": True,
}


@pytest.fixture
def registration_settings(database, migration_config, tmp_path, monkeypatch):
    command.upgrade(migration_config, "head")
    queue = Config(str(Path(migration_config.config_file_name)), ini_section="queue")
    queue.attributes["settings"] = database
    command.upgrade(queue, "head")
    # Windows tests exercise the protocol around PostgreSQL. Chromium against Linux
    # Compose exercises fsync and the actual journal implementation.
    if not hasattr(os, "O_DIRECTORY"):
        monkeypatch.setattr(registration, "sync_directory", lambda path: None)
        markers = {}

        def publish(path, account, change, previous):
            if markers.get(account) != change:
                assert markers.get(account) == previous
                markers[account] = change

        monkeypatch.setattr(registration, "publish_marker", publish)
    return database.model_copy(update={"security_marker_dir": tmp_path})


async def post(http, route, csrf, body):
    return await http.post(PATH + route, json=body, headers={**ORIGIN, "X-CSRF-Token": csrf})


def mail_token(payload: bytes) -> str:
    assert payload.isascii() and b"\n" not in payload.replace(b"\r\n", b"")
    email = BytesParser(policy=policy.default).parsebytes(payload)
    match = re.search(r"/verify-email#([A-Za-z0-9_-]{43})", email.get_content())
    assert match is not None
    return match[1]


async def fetch(app, worker_id):
    job = await app.job_manager.fetch_job(["security_mail"], worker_id)
    assert job is not None
    return job


async def deliver(sessions, settings, job):
    await verification_mail.deliver(sessions, settings, job, UUID(job.task_kwargs["operation_id"]))


def test_registration_resend_activation_and_rate_limits(registration_settings, monkeypatch):
    sent = []

    def send(host, port, sender, recipient, message):
        sent.append((recipient, mail_token(message)))
        return Delivery.SENT

    monkeypatch.setattr(verification_mail, "send_local_email", send)

    async def exercise():
        app = create_app(registration_settings)
        async with (
            app.router.lifespan_context(app),
            client(app) as first,
            client(app) as second,
            app.state.queue.open_async(),
        ):
            queue = app.state.queue
            sessions = app.state.db_sessions
            worker = await queue.job_manager.register_worker()
            csrf, csrf_other = await asyncio.gather(guest(first), guest(second))
            invalid = await post(first, "/register", csrf, {**BODY, "role": "admin"})
            assert invalid.status_code == 422
            invalid = await post(first, "/register", csrf, {**BODY, "consent_accepted": 1})
            assert invalid.status_code == 422
            invalid = await post(first, "/register", csrf, {**BODY, "consent_version": "old"})
            assert invalid.status_code == 422
            invalid = await post(first, "/register", csrf, {**BODY, "password": "short"})
            assert invalid.json()["code"] == "WEAK_PASSWORD"

            replies = await asyncio.gather(
                post(first, "/register", csrf, BODY),
                post(second, "/register", csrf_other, {**BODY, "email": f" {EMAIL.upper()} "}),
            )
            for response in replies:
                assert response.status_code == 202
                assert response.json() == {"accepted": True}
                assert response.headers["cache-control"] == "private, no-store"
                assert "set-cookie" not in response.headers
            async with sessions.begin() as db:
                account = await one(db, "SELECT * FROM accounts WHERE email = :email", email=EMAIL)
                assert account.role == "client" and account.status == "pending"
                assert account.password_hash != PASSWORD and account.pending_change_id is None
                assert account.applied_change_id is not None
                assert account.consent_version == registration.CONSENT_VERSION
                assert account.consented_at is not None
                assert (await one(db, "SELECT count(*) AS n FROM account_tokens")).n == 1
                assert (await one(db, "SELECT count(*) AS n FROM procrastinate_jobs")).n == 1
            reply = await login(first, csrf, password=PASSWORD, email=EMAIL)
            assert reply.status_code == 403 and reply.json()["code"] == "EMAIL_NOT_VERIFIED"
            assert (await first.get(PATH + "/me")).status_code == 401
            assert (
                await login(first, csrf, password="wrong violet pass", email=EMAIL)
            ).status_code == 401

            initial = await fetch(queue, worker)
            assert set(initial.task_kwargs) == {"operation_id", "deadline"}
            await deliver(sessions, registration_settings, initial)
            await queue.job_manager.finish_job(initial, Status.SUCCEEDED, False)
            assert sent[0][0] == EMAIL
            previous = sent[0][1]
            assert (
                await post(first, "/resend-verification", csrf, {"email": "absent@example.com"})
            ).json() == {"accepted": True}
            assert (await post(first, "/resend-verification", csrf, {"email": EMAIL})).json() == {
                "accepted": True
            }
            fresh = await fetch(queue, worker)
            await deliver(sessions, registration_settings, fresh)
            await queue.job_manager.finish_job(fresh, Status.SUCCEEDED, False)
            assert sent[1][0] == EMAIL
            raw = sent[1][1]
            async with sessions.begin() as db:
                stored = await one(
                    db,
                    "SELECT * FROM account_tokens WHERE id=:id",
                    id=UUID(fresh.task_kwargs["operation_id"]),
                )
                assert stored.token_hash == token_digest(raw)
                unchanged = await one(
                    db, "SELECT pending_expires_at FROM accounts WHERE id=:id", id=account.id
                )
                assert unchanged.pending_expires_at == account.pending_expires_at

            for token, password in [
                (previous, PASSWORD),
                ("garbage", PASSWORD),
                (raw, "wrong violet pass"),
            ]:
                response = await post(
                    first, "/verify-email", csrf, {"token": token, "password": password}
                )
                assert response.status_code == 422
                assert response.json()["code"] == "INVALID_OR_EXPIRED_TOKEN"
                assert "token" not in response.json() and "password" not in response.json()

            body = {"token": raw, "password": PASSWORD}
            results = await asyncio.gather(
                post(first, "/verify-email", csrf, body),
                post(second, "/verify-email", csrf_other, body),
            )
            assert sorted(reply.status_code for reply in results) == [204, 422]
            assert (await first.get(PATH + "/me")).status_code == 401
            replay = await post(first, "/verify-email", csrf, body)
            assert replay.status_code == 422 and replay.json()["code"] == "INVALID_OR_EXPIRED_TOKEN"
            async with sessions.begin() as db:
                activated = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account.id)
                token = await one(
                    db,
                    "SELECT used_at FROM account_tokens WHERE id = :id",
                    id=UUID(fresh.task_kwargs["operation_id"]),
                )
                assert activated.applied_change_id != account.applied_change_id
                assert activated.status == "active" and activated.security_version == 1
                assert activated.pending_change_id is None
                assert activated.email_verified_at == token.used_at
            assert (await login(first, csrf, password=PASSWORD, email=EMAIL)).status_code == 200
            assert (await first.get(PATH + "/me")).json()["email_verified"] is True

            for _ in range(3):
                assert (
                    await post(
                        second, "/resend-verification", csrf_other, {"email": "rate@example.com"}
                    )
                ).status_code == 202
            limited = await post(
                second, "/resend-verification", csrf_other, {"email": "RATE@example.com"}
            )
            assert limited.status_code == 429 and int(limited.headers["Retry-After"]) > 0
            forbidden = await post(second, "/register", "bad", BODY)
            assert forbidden.status_code == 403
            forbidden = await post(second, "/register", "bad", BODY)
            assert forbidden.status_code == 429

    run(exercise())


@pytest.mark.parametrize(
    "interruption",
    ["before_send", "after_send", "unknown_response", "persistence_failure", "raw_fence_failure"],
)
def test_retry_failure_fencing_and_token_deadline(registration_settings, monkeypatch, interruption):
    sent = []
    tokens = []
    outcome = None

    class WorkerCrash(Exception):
        pass

    def send(host, port, sender, recipient, message):
        token = mail_token(message)
        tokens.append(token)
        if outcome is None and interruption == "before_send":
            raise WorkerCrash
        sent.append(token)
        if outcome is None and interruption == "after_send":
            raise WorkerCrash
        if outcome is None and interruption == "persistence_failure":
            return Delivery.RETRY
        if outcome is None and interruption == "raw_fence_failure":
            return Delivery.SENT
        return outcome or Delivery.UNKNOWN

    monkeypatch.setattr(verification_mail, "send_local_email", send)
    if interruption == "raw_fence_failure":
        driver_execute = psycopg.AsyncConnection.execute

        async def fail_post_send_fence(connection, query, *args, **kwargs):
            if sent and outcome is None and query == verification_mail.LOCK_OWNED_ATTEMPT:
                raise psycopg.OperationalError("Synthetic connection loss after SMTP accepted")
            return await driver_execute(connection, query, *args, **kwargs)

        monkeypatch.setattr(psycopg.AsyncConnection, "execute", fail_post_send_fence)
    if interruption == "persistence_failure":
        saved = verification_mail.execute

        async def fail_result_write(db, query, **values):
            if outcome is None and query.startswith("DELETE FROM security_mail_attempts"):
                raise OperationalError(
                    "Persist SMTP result", {}, OSError(), connection_invalidated=True
                )
            await saved(db, query, **values)

        monkeypatch.setattr(verification_mail, "execute", fail_result_write)

    async def exercise():
        nonlocal outcome
        app = create_app(registration_settings)
        async with (
            app.router.lifespan_context(app),
            client(app) as http,
            app.state.queue.open_async(),
        ):
            queue = app.state.queue
            sessions = app.state.db_sessions
            worker = await queue.job_manager.register_worker()
            csrf = await guest(http)
            assert (await post(http, "/register", csrf, BODY)).status_code == 202
            initial = await fetch(queue, worker)
            failure = {
                "unknown_response": verification_mail.DeliveryRetry,
                "persistence_failure": OperationalError,
                "raw_fence_failure": psycopg.OperationalError,
            }.get(interruption, WorkerCrash)
            with pytest.raises(failure) as raised:
                await deliver(sessions, registration_settings, initial)
            if interruption == "persistence_failure":
                task = queue.tasks["identity.verification_mail"]
                assert task.get_retry_exception(raised.value, initial) is not None
            async with sessions.begin() as db:
                await execute(
                    db,
                    "UPDATE procrastinate_workers SET last_heartbeat=now() - interval '1 minute'"
                    " WHERE id=:id",
                    id=worker,
                )
                assert (await one(db, "SELECT count(*) AS n FROM security_mail_attempts")).n == 1
            if interruption == "raw_fence_failure":
                task = queue.tasks["identity.verification_mail"]
                scheduled = task.get_retry_exception(raised.value, initial)
                assert scheduled is not None
                outcome = Delivery.SENT
                await queue.job_manager.retry_job(initial, scheduled.retry_decision.retry_at)
            else:
                assert await recover_stalled_jobs(queue) == 1
            async with sessions.begin() as db:
                waiting = await one(
                    db, "SELECT scheduled_at FROM procrastinate_jobs WHERE id=:id", id=initial.id
                )
                assert waiting.scheduled_at > await server_time(db) + timedelta(seconds=15)
                await execute(
                    db,
                    "UPDATE procrastinate_jobs SET scheduled_at=now() WHERE id=:id",
                    id=initial.id,
                )
            retry = await fetch(queue, await queue.job_manager.register_worker())
            assert retry.attempts == 1
            await deliver(sessions, registration_settings, initial)
            assert len(tokens) == 1
            assert len(sent) == (0 if interruption == "before_send" else 1)
            outcome = Delivery.SENT if interruption == "raw_fence_failure" else Delivery.REJECTED
            await deliver(sessions, registration_settings, retry)
            await queue.job_manager.finish_job(retry, Status.SUCCEEDED, False)
            assert len(tokens) == 2 and token_digest(tokens[0]) != token_digest(tokens[1])
            assert (
                await post(http, "/verify-email", csrf, {"token": tokens[0], "password": PASSWORD})
            ).json()["code"] == "INVALID_OR_EXPIRED_TOKEN"
            async with sessions.begin() as db:
                token = await one(db, "SELECT * FROM account_tokens")
                assert token.delivery_attempt == 2
                assert token.delivery_state == ("sent" if outcome is Delivery.SENT else "failed")
                assert (await one(db, "SELECT count(*) AS n FROM security_mail_attempts")).n == 1
                await execute(db, "UPDATE account_tokens SET purpose='password_reset'")
            assert (
                await post(http, "/verify-email", csrf, {"token": tokens[1], "password": PASSWORD})
            ).json()["code"] == "INVALID_OR_EXPIRED_TOKEN"
            async with sessions.begin() as db:
                await execute(
                    db,
                    """
                    UPDATE account_tokens SET purpose='email_verification',
                        issued_at=now() - interval '1 minute', expires_at=now()
                    """,
                )
            assert (
                await post(http, "/verify-email", csrf, {"token": tokens[1], "password": PASSWORD})
            ).json()["code"] == "INVALID_OR_EXPIRED_TOKEN"
            async with sessions.begin() as db:
                await execute(db, "UPDATE accounts SET pending_expires_at=now()")
            await cleanup_expired(sessions)
            async with sessions.begin() as db:
                assert (await one(db, "SELECT count(*) AS n FROM accounts")).n == 0
                assert (await one(db, "SELECT count(*) AS n FROM account_tokens")).n == 0
                assert (await one(db, "SELECT count(*) AS n FROM security_mail_attempts")).n == 1

    run(exercise())


def test_resend_fences_an_in_flight_delivery(registration_settings, monkeypatch):
    async def exercise():
        loop = asyncio.get_running_loop()
        admitted = asyncio.Event()
        release = Event()
        tokens = []

        def send(host, port, sender, recipient, message):
            tokens.append(mail_token(message))
            if len(tokens) == 1:
                loop.call_soon_threadsafe(admitted.set)
                assert release.wait(10)
            return Delivery.SENT

        monkeypatch.setattr(verification_mail, "send_local_email", send)
        app = create_app(registration_settings)
        async with (
            app.router.lifespan_context(app),
            client(app) as http,
            app.state.queue.open_async(),
        ):
            queue = app.state.queue
            sessions = app.state.db_sessions
            csrf = await guest(http)
            assert (await post(http, "/register", csrf, BODY)).status_code == 202
            first = await fetch(queue, await queue.job_manager.register_worker())
            async with asyncio.TaskGroup() as deliveries:
                deliveries.create_task(deliver(sessions, registration_settings, first))
                try:
                    await asyncio.wait_for(admitted.wait(), timeout=10)
                    resent = await post(http, "/resend-verification", csrf, {"email": EMAIL})
                    assert resent.status_code == 202
                    second = await fetch(queue, await queue.job_manager.register_worker())
                    await deliver(sessions, registration_settings, second)
                finally:
                    release.set()
            async with sessions.begin() as db:
                old = await one(
                    db,
                    "SELECT delivery_state FROM account_tokens WHERE id=:id",
                    id=UUID(first.task_kwargs["operation_id"]),
                )
                assert old.delivery_state == "cancelled"
                assert (await one(db, "SELECT count(*) AS n FROM security_mail_attempts")).n == 0
            for raw, status in zip(tokens, (422, 204), strict=True):
                reply = await post(
                    http, "/verify-email", csrf, {"token": raw, "password": PASSWORD}
                )
                assert reply.status_code == status

    run(exercise())


def test_enqueue_rollback_keeps_registration_closed(registration_settings, monkeypatch):
    dequeue = registration.enqueue_in_transaction
    failing = True

    async def fail_after_enqueue(*args, **kwargs):
        await dequeue(*args, **kwargs)
        if failing:
            raise RuntimeError("Simulated rollback after enqueue")

    monkeypatch.setattr(registration, "enqueue_in_transaction", fail_after_enqueue)

    async def exercise():
        nonlocal failing
        app = create_app(registration_settings)
        async with app.router.lifespan_context(app), client(app) as http:
            csrf = await guest(http)
            reply = await post(http, "/register", csrf, BODY)
            assert reply.status_code == 500
            async with app.state.db_sessions.begin() as db:
                account = await one(db, "SELECT * FROM accounts")
                assert account.pending_change_id is not None and account.applied_change_id is None
                assert (await one(db, "SELECT count(*) AS n FROM account_tokens")).n == 0
                assert (await one(db, "SELECT count(*) AS n FROM procrastinate_jobs")).n == 0
            assert (await login(http, csrf, password=PASSWORD, email=EMAIL)).status_code == 401
            assert (
                await post(http, "/resend-verification", csrf, {"email": EMAIL})
            ).status_code == 202
            failing = False
            wrong_password = {**BODY, "password": "A different synthetic passphrase"}
            assert (await post(http, "/register", csrf, wrong_password)).status_code == 202
            async with app.state.db_sessions.begin() as db:
                assert (await one(db, "SELECT count(*) AS n FROM procrastinate_jobs")).n == 0
            assert (await post(http, "/register", csrf, BODY)).status_code == 202
            assert (await post(http, "/register", csrf, BODY)).status_code == 202
            async with app.state.db_sessions.begin() as db:
                recovered = await one(db, "SELECT * FROM accounts")
                assert (
                    recovered.id == account.id and recovered.password_hash == account.password_hash
                )
                assert recovered.applied_change_id == account.pending_change_id
                assert recovered.pending_change_id is None
                assert (await one(db, "SELECT count(*) AS n FROM procrastinate_jobs")).n == 1
                assert (await one(db, "SELECT count(*) AS n FROM account_tokens")).n == 1

    run(exercise())


@pytest.mark.parametrize("published", [False, True])
def test_expired_interrupted_verification_can_be_replaced(
    registration_settings, monkeypatch, published
):
    sent = []

    def send(host, port, sender, recipient, message):
        sent.append(mail_token(message))
        return Delivery.SENT

    monkeypatch.setattr(verification_mail, "send_local_email", send)

    async def exercise():
        app = create_app(registration_settings)
        async with (
            app.router.lifespan_context(app),
            client(app) as http,
            app.state.queue.open_async(),
        ):
            queue = app.state.queue
            sessions = app.state.db_sessions
            worker = await queue.job_manager.register_worker()
            csrf = await guest(http)
            assert (await post(http, "/register", csrf, BODY)).status_code == 202
            initial = await fetch(queue, worker)
            await deliver(sessions, registration_settings, initial)
            await queue.job_manager.finish_job(initial, Status.SUCCEEDED, False)

            service = app.state.registration
            publish = service._publish

            async def interrupt(account, change, previous):
                if published:
                    await publish(account, change, previous)
                raise IdentityError(HTTPStatus.SERVICE_UNAVAILABLE, "SERVICE_UNAVAILABLE")

            monkeypatch.setattr(service, "_publish", interrupt)
            expired_body = {"token": sent[0], "password": PASSWORD}
            assert (await post(http, "/verify-email", csrf, expired_body)).status_code == 503
            monkeypatch.setattr(service, "_publish", publish)
            async with sessions.begin() as db:
                pending = await one(db, "SELECT * FROM accounts")
                assert pending.pending_change_id is not None
                assert pending.applied_change_id != pending.pending_change_id
                assert pending.status == "pending"
                await execute(
                    db,
                    """
                    UPDATE account_tokens
                    SET issued_at = now() - interval '1 minute', expires_at = now()
                    """,
                )
            assert (await post(http, "/verify-email", csrf, expired_body)).status_code == 422
            assert (
                await post(http, "/resend-verification", csrf, {"email": EMAIL})
            ).status_code == 202
            newer = await fetch(queue, worker)
            await deliver(sessions, registration_settings, newer)
            assert len(sent) == 2
            assert (
                await post(
                    http,
                    "/verify-email",
                    csrf,
                    {"token": sent[1], "password": "A different synthetic passphrase"},
                )
            ).status_code == 422
            async with sessions.begin() as db:
                unchanged = await one(db, "SELECT * FROM accounts")
                assert unchanged.pending_change_id == pending.pending_change_id
                assert unchanged.applied_change_id == pending.applied_change_id
                assert unchanged.pending_expires_at == pending.pending_expires_at
            assert (
                await post(http, "/verify-email", csrf, {"token": sent[1], "password": PASSWORD})
            ).status_code == 204
            async with sessions.begin() as db:
                activated = await one(db, "SELECT * FROM accounts")
                assert activated.applied_change_id not in (
                    pending.applied_change_id,
                    pending.pending_change_id,
                )
                assert activated.pending_change_id is None and activated.status == "active"
                assert activated.pending_verification_previous_id is None
                consumed = await one(db, "SELECT id FROM account_tokens WHERE used_at IS NOT NULL")
                assert consumed.id == UUID(newer.task_kwargs["operation_id"])

    run(exercise())


def test_verification_commit_rechecks_the_guest_session(registration_settings, monkeypatch):
    sent = []
    other_email = "existing-client@example.com"

    def send(host, port, sender, recipient, message):
        sent.append(mail_token(message))
        return Delivery.SENT

    monkeypatch.setattr(verification_mail, "send_local_email", send)

    async def exercise():
        app = create_app(registration_settings)
        async with (
            app.router.lifespan_context(app),
            client(app) as first,
            client(app) as second,
            app.state.queue.open_async(),
        ):
            queue = app.state.queue
            sessions = app.state.db_sessions
            await insert_account(sessions, HASHER.hash(PASSWORD), email=other_email)
            csrf = await guest(first)
            assert (await post(first, "/register", csrf, BODY)).status_code == 202
            initial = await fetch(queue, await queue.job_manager.register_worker())
            await deliver(sessions, registration_settings, initial)
            service = app.state.registration
            publish = service._publish

            async def switch_session(account, change, previous):
                await publish(account, change, previous)
                assert (
                    await login(first, csrf, password=PASSWORD, email=other_email)
                ).status_code == 200

            monkeypatch.setattr(service, "_publish", switch_session)
            body = {"token": sent[0], "password": PASSWORD}
            assert (await post(first, "/verify-email", csrf, body)).status_code == 401
            monkeypatch.setattr(service, "_publish", publish)
            async with sessions.begin() as db:
                pending = await one(db, "SELECT * FROM accounts WHERE email=:email", email=EMAIL)
                token = await one(db, "SELECT used_at FROM account_tokens")
                assert pending.status == "pending" and token.used_at is None
            assert (
                await post(second, "/verify-email", await guest(second), body)
            ).status_code == 204

    run(exercise())
