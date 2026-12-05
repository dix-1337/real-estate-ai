import asyncio
import os
import re
from datetime import timedelta
from email import policy
from email.parser import BytesParser
from pathlib import Path
from threading import Event
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from procrastinate.jobs import Status
from test_identity_postgres import ORIGIN, PATH, client, guest, login, run

from real_estate_ai.infrastructure.email import Delivery
from real_estate_ai.infrastructure.queue import recover_stalled_jobs
from real_estate_ai.main import create_app
from real_estate_ai.modules.identity import registration, verification_mail
from real_estate_ai.modules.identity.repositories import execute, one, server_time
from real_estate_ai.modules.identity.security import token_digest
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


@pytest.mark.parametrize("interruption", ["before_send", "after_send", "unknown_response"])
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
        return outcome or Delivery.UNKNOWN

    monkeypatch.setattr(verification_mail, "send_local_email", send)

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
            failure = (
                verification_mail.DeliveryRetry
                if interruption == "unknown_response"
                else WorkerCrash
            )
            with pytest.raises(failure):
                await deliver(sessions, registration_settings, initial)
            async with sessions.begin() as db:
                await execute(
                    db,
                    "UPDATE procrastinate_workers SET last_heartbeat=now() - interval '1 minute'"
                    " WHERE id=:id",
                    id=worker,
                )
                assert (await one(db, "SELECT count(*) AS n FROM security_mail_attempts")).n == 1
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
            outcome = Delivery.REJECTED
            await deliver(sessions, registration_settings, retry)
            await queue.job_manager.finish_job(retry, Status.SUCCEEDED, False)
            assert len(tokens) == 2 and token_digest(tokens[0]) != token_digest(tokens[1])
            assert (
                await post(http, "/verify-email", csrf, {"token": tokens[0], "password": PASSWORD})
            ).json()["code"] == "INVALID_OR_EXPIRED_TOKEN"
            async with sessions.begin() as db:
                token = await one(db, "SELECT * FROM account_tokens")
                assert token.delivery_attempt == 2 and token.delivery_state == "failed"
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

    async def fail_after_enqueue(*args, **kwargs):
        await dequeue(*args, **kwargs)
        raise RuntimeError("Simulated rollback after enqueue")

    monkeypatch.setattr(registration, "enqueue_in_transaction", fail_after_enqueue)

    async def exercise():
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

    run(exercise())
