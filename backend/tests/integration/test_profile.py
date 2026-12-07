import asyncio
import re
from email import policy
from email.parser import BytesParser
from uuid import UUID

from test_identity_postgres import ORIGIN, PATH, client, guest, login, run
from test_recovery import NEW_PASSWORD, OLD_PASSWORD, OTHER_PASSWORD, setup_account
from test_registration import BODY, fetch, post

from real_estate_ai.infrastructure.email import Delivery
from real_estate_ai.main import create_app
from real_estate_ai.modules.identity import profile, verification_mail
from real_estate_ai.modules.identity.repositories import execute, one
from real_estate_ai.modules.identity.security import token_digest
from real_estate_ai.modules.identity.tasks import cleanup_expired

ACCOUNT = "/api/v1/account"
FIRST_EMAIL = "profile-first@example.com"
SECOND_EMAIL = "profile-second@example.com"
TARGET = "profile-target@example.com"


async def sign_in(http, email=FIRST_EMAIL, password=OLD_PASSWORD):
    response = await login(http, await guest(http), password, email)
    assert response.status_code == 200
    return response.json()["csrf_token"]


async def mutate(http, endpoint, csrf, body, method="POST"):
    return await http.request(
        method, ACCOUNT + endpoint, json=body, headers={**ORIGIN, "X-CSRF-Token": csrf}
    )


async def request_email(http, csrf, email=TARGET, password=OLD_PASSWORD):
    return await mutate(
        http, "/change-email", csrf, {"current_password": password, "new_email": email}
    )


async def confirm(http, csrf, token):
    return await mutate(http, "/confirm-email", csrf, {"token": token})


async def change_password(http, csrf, password=NEW_PASSWORD, current=OLD_PASSWORD):
    return await mutate(
        http, "/change-password", csrf, {"current_password": current, "new_password": password}
    )


def capture_mail(monkeypatch):
    deliveries = []

    def send(host, port, sender, recipient, message):
        parsed = BytesParser(policy=policy.default).parsebytes(message)
        assert parsed["To"] == recipient
        deliveries.append((recipient, parsed.get_content()))
        return Delivery.SENT

    monkeypatch.setattr(verification_mail, "send_local_email", send)
    return deliveries


async def deliver_link(app, worker, deliveries, recipient=TARGET):
    job = await fetch(app.state.queue, worker)
    assert job.task_name == "identity.email_change_mail"
    assert set(job.task_kwargs) == {"operation_id", "deadline"}
    operation = UUID(job.task_kwargs["operation_id"])
    await verification_mail.deliver(
        app.state.db_sessions,
        app.state.settings,
        job,
        operation,
        verification_mail.EMAIL_CHANGE_PURPOSE,
    )
    to, message = deliveries[-1]
    assert to == recipient
    link = re.search(r"/confirm-email#([A-Za-z0-9_-]{43})", message)
    assert link is not None
    return operation, link[1]


def test_profile_patch_role_scope_null_and_validation(identity_mail_settings):
    async def exercise():
        app = create_app(identity_mail_settings)
        async with (
            app.router.lifespan_context(app),
            client(app) as first,
            client(app) as second,
            client(app) as admin,
            client(app) as outsider,
        ):
            await setup_account(app, FIRST_EMAIL)
            agent_id, _ = await setup_account(app, SECOND_EMAIL)
            admin_email = "profile-admin@example.com"
            admin_id, _ = await setup_account(app, admin_email)
            async with app.state.db_sessions.begin() as db:
                await execute(db, "UPDATE accounts SET role = 'agent' WHERE id = :id", id=agent_id)
                await execute(db, "UPDATE accounts SET role = 'admin' WHERE id = :id", id=admin_id)
            first_csrf = await sign_in(first)
            second_csrf = await sign_in(second, SECOND_EMAIL)
            admin_csrf = await sign_in(admin, admin_email)
            guest_csrf = await guest(outsider)
            assert (await mutate(outsider, "/profile", guest_csrf, {}, "PATCH")).status_code == 401
            assert (await mutate(first, "/profile", second_csrf, {}, "PATCH")).status_code == 403
            wrong_origin = await first.patch(
                ACCOUNT + "/profile", json={}, headers={"Origin": "http://example.com"}
            )
            assert wrong_origin.status_code == 403

            for body in (
                {"id": str(agent_id)},
                {"role": "admin"},
                {"status": "blocked"},
                {"email": TARGET},
                {"security_version": 1},
                {"first_name": "A\n"},
                {"first_name": " "},
                {"first_name": "a" * 101},
                {"phone": "+01234567"},
                {"phone": "+٣٤٥٦٧٨٩٠"},
                {"phone": "+12345678\n"},
                {"phone": 12345678},
            ):
                denied = await mutate(first, "/profile", first_csrf, body, "PATCH")
                assert denied.status_code == 422
            patched = await mutate(
                first,
                "/profile",
                first_csrf,
                {"first_name": "  Яна  ", "last_name": "Мельник", "phone": "+375291234567"},
                "PATCH",
            )
            assert patched.status_code == 200
            assert patched.headers["cache-control"] == "private, no-store"
            assert patched.json()["first_name"] == "Яна"
            cleared = await mutate(first, "/profile", first_csrf, {"last_name": None}, "PATCH")
            assert cleared.json()["last_name"] is None
            assert cleared.json()["phone"] == "+375291234567"
            for http, csrf, role in ((second, second_csrf, "agent"), (admin, admin_csrf, "admin")):
                other = await http.get(PATH + "/me")
                assert other.json()["first_name"] is None
                own = await mutate(http, "/profile", csrf, {"first_name": role}, "PATCH")
                assert own.json()["first_name"] == own.json()["role"] == role
            assert (await first.get(PATH + "/me")).json() == cleared.json()

    run(exercise())


def test_password_change_fails_closed_and_retries_only_original_values(
    identity_mail_settings, monkeypatch
):
    async def exercise():
        app = create_app(identity_mail_settings)
        async with app.router.lifespan_context(app), client(app) as owner, client(app) as other:
            account, original = await setup_account(app, FIRST_EMAIL)
            csrf = await sign_in(owner)
            other_csrf = await sign_in(other)
            invalid = await change_password(owner, csrf, current="Wrong synthetic password")
            assert invalid.json()["code"] == "INVALID_CREDENTIALS"
            assert OLD_PASSWORD not in invalid.text
            same = await change_password(owner, csrf, password=OLD_PASSWORD)
            assert same.json()["code"] == "WEAK_PASSWORD"

            def unavailable(directory):
                raise OSError("Unwritable journal")

            with monkeypatch.context() as patch:
                patch.setattr(profile, "check_marker_directory", unavailable)
                assert (await change_password(owner, csrf)).status_code == 503
            async with app.state.db_sessions.begin() as db:
                state = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account)
                assert state.pending_change_id is None and state.applied_change_id == original
            assert (await owner.get(PATH + "/me")).status_code == 200

            publish = profile.publish_security_change

            async def fail_after_publish(*args):
                await publish(*args)
                raise profile.IdentityError(*profile.UNAVAILABLE)

            with monkeypatch.context() as patch:
                patch.setattr(profile, "publish_security_change", fail_after_publish)
                assert (await change_password(owner, csrf)).status_code == 503
            assert (await owner.get(PATH + "/me")).status_code == 401
            assert (await change_password(other, other_csrf)).status_code == 401
            assert (await other.post(PATH + "/bootstrap", json={}, headers=ORIGIN)).json()[
                "kind"
            ] == "guest"
            resumed = await owner.post(PATH + "/bootstrap", json={}, headers=ORIGIN)
            assert resumed.json() == {"kind": "account", "account": None, "csrf_token": csrf}
            new_csrf = resumed.json()["csrf_token"]
            guarded = await mutate(owner, "/profile", new_csrf, {"first_name": "Denied"}, "PATCH")
            assert guarded.status_code == 401
            assert (await request_email(owner, new_csrf)).status_code == 401
            assert (await change_password(owner, csrf, password=OTHER_PASSWORD)).status_code == 409
            done = await change_password(owner, new_csrf)
            assert done.status_code == 204 and "Max-Age=0" in done.headers["set-cookie"]
            assert (await other.get(PATH + "/me")).status_code == 401
            assert (
                await login(owner, await guest(owner), OLD_PASSWORD, FIRST_EMAIL)
            ).status_code == 401
            await sign_in(owner, password=NEW_PASSWORD)
            async with app.state.db_sessions.begin() as db:
                state = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account)
                assert state.pending_change_id is None and state.applied_change_id != original
                assert state.security_version == 1
                event = await one(
                    db, "SELECT * FROM security_audit WHERE action = 'password_changed'"
                )
                assert event.actor_account_id == account

    run(exercise())


def test_email_confirmation_claim_serializes_against_other_confirmation_and_registration(
    identity_mail_settings, monkeypatch
):
    deliveries = capture_mail(monkeypatch)

    async def exercise():
        app = create_app(identity_mail_settings)
        async with (
            app.router.lifespan_context(app),
            app.state.queue.open_async(),
            client(app) as first,
            client(app) as second,
            client(app) as device,
            client(app) as stranger,
        ):
            first_id, _ = await setup_account(app, FIRST_EMAIL)
            await setup_account(app, SECOND_EMAIL)
            first_csrf, second_csrf = await sign_in(first), await sign_in(second, SECOND_EMAIL)
            await sign_in(device)
            worker = await app.state.queue.job_manager.register_worker()
            invalid = await request_email(first, first_csrf, password="Wrong synthetic password")
            assert invalid.json()["code"] == "INVALID_CREDENTIALS"
            for http, csrf in ((first, first_csrf), (second, second_csrf)):
                response = await request_email(http, csrf, "  PROFILE-TARGET@example.com ")
                assert response.status_code == 202
            first_op, first_token = await deliver_link(app, worker, deliveries)
            second_op, second_token = await deliver_link(app, worker, deliveries)
            assert first_op != second_op
            assert (await first.get(PATH + "/me")).json()["email"] == FIRST_EMAIL
            assert (await confirm(second, second_csrf, first_token)).status_code == 422

            publish = profile.publish_security_change
            reached, release = asyncio.Event(), asyncio.Event()

            async def pause_before_publish(directory, account, change, previous):
                if account == first_id:
                    reached.set()
                    await release.wait()
                await publish(directory, account, change, previous)

            with monkeypatch.context() as patch:
                patch.setattr(profile, "publish_security_change", pause_before_publish)
                winning = asyncio.create_task(confirm(first, first_csrf, first_token))
                try:
                    await asyncio.wait_for(reached.wait(), timeout=5)
                    conflict = await confirm(second, second_csrf, second_token)
                    assert conflict.status_code == 409
                    assert conflict.json()["code"] == "EMAIL_UNAVAILABLE"
                    assert (
                        await post(
                            stranger, "/register", await guest(stranger), {**BODY, "email": TARGET}
                        )
                    ).status_code == 202
                    async with app.state.db_sessions.begin() as db:
                        assert (
                            await one(
                                db, "SELECT id FROM accounts WHERE email = :email", email=TARGET
                            )
                            is None
                        )
                finally:
                    release.set()
                    done = await winning
            assert done.status_code == 204 and "Max-Age=0" in done.headers["set-cookie"]
            assert (await device.get(PATH + "/me")).status_code == 401
            assert (await second.get(PATH + "/me")).json()["email"] == SECOND_EMAIL
            csrf = await sign_in(first, TARGET)
            assert (await confirm(first, csrf, first_token)).status_code == 422
            job = await fetch(app.state.queue, worker)
            assert job.task_name == "identity.email_change_notice"
            assert set(job.task_kwargs) == {"operation_id", "deadline"}
            await verification_mail.deliver_email_change_notice(
                app.state.db_sessions,
                app.state.settings,
                job,
                UUID(job.task_kwargs["operation_id"]),
            )
            recipient, text = deliveries[-1]
            assert recipient == FIRST_EMAIL and "изменён" in text
            assert TARGET not in text and first_token not in text and "http" not in text
            async with app.state.db_sessions.begin() as db:
                assert await one(db, "SELECT id FROM email_change_notices") is None
                assert await one(db, "SELECT id FROM security_mail_attempts") is None
                event = await one(db, "SELECT * FROM security_audit WHERE action = 'email_changed'")
                assert event.actor_account_id == first_id

    run(exercise())


def test_email_enqueue_rollback_and_expiry_at_admission(identity_mail_settings, monkeypatch):
    deliveries = capture_mail(monkeypatch)

    async def exercise():
        app = create_app(identity_mail_settings)
        async with (
            app.router.lifespan_context(app),
            app.state.queue.open_async(),
            client(app) as owner,
        ):
            account, original = await setup_account(app, FIRST_EMAIL)
            csrf = await sign_in(owner)
            worker = await app.state.queue.job_manager.register_worker()
            assert (await request_email(owner, csrf)).status_code == 202
            operation, token = await deliver_link(app, worker, deliveries)
            original_enqueue = profile.enqueue_in_transaction

            async def failed_enqueue(*args, **kwargs):
                await original_enqueue(*args, **kwargs)
                raise RuntimeError("Simulated enqueue failure after insertion")

            with monkeypatch.context() as patch:
                patch.setattr(profile, "enqueue_in_transaction", failed_enqueue)
                assert (await request_email(owner, csrf, "other@example.com")).status_code == 503
            async with app.state.db_sessions.begin() as db:
                token_row = await one(
                    db, "SELECT * FROM account_tokens WHERE id = :id", id=operation
                )
                assert token_row.revoked_at is None

                await execute(
                    db,
                    """
                    UPDATE account_tokens SET expires_at = issued_at + interval '1 ms'
                    WHERE id = :id
                    """,
                    id=operation,
                )
            expired = await confirm(owner, csrf, token)
            assert expired.json()["code"] == "INVALID_OR_EXPIRED_TOKEN"
            async with app.state.db_sessions.begin() as db:
                await execute(
                    db,
                    "UPDATE account_tokens SET expires_at = operation_expires_at WHERE id = :id",
                    id=operation,
                )

            def unavailable(directory):
                raise OSError("Unwritable journal")

            with monkeypatch.context() as patch:
                patch.setattr(profile, "check_marker_directory", unavailable)
                assert (await confirm(owner, csrf, token)).status_code == 503
            async with app.state.db_sessions.begin() as db:
                state = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account)
                assert state.pending_change_id is None and state.applied_change_id == original

            with monkeypatch.context() as patch:
                patch.setattr(profile, "enqueue_in_transaction", failed_enqueue)
                assert (await confirm(owner, csrf, token)).status_code == 503
            async with app.state.db_sessions.begin() as db:
                state = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account)
                token_row = await one(
                    db, "SELECT * FROM account_tokens WHERE id = :id", id=operation
                )
                assert state.email == FIRST_EMAIL and state.pending_email == TARGET
                assert token_row.used_at is None
                assert await one(db, "SELECT id FROM email_change_notices") is None

            publish = profile.publish_security_change

            async def expire_while_admitted(*args):
                async with app.state.db_sessions.begin() as db:
                    await execute(
                        db,
                        """
                        UPDATE account_tokens SET expires_at = statement_timestamp(),
                            operation_expires_at = statement_timestamp()
                        WHERE id = :id
                        """,
                        id=operation,
                    )
                await cleanup_expired(app.state.db_sessions)
                await publish(*args)

            with monkeypatch.context() as patch:
                patch.setattr(profile, "publish_security_change", expire_while_admitted)
                resumed = await owner.post(PATH + "/bootstrap", json={}, headers=ORIGIN)
                assert resumed.json() == {"kind": "account", "account": None, "csrf_token": csrf}
                assert (
                    await change_password(owner, resumed.json()["csrf_token"])
                ).status_code == 401
                assert (
                    await confirm(owner, resumed.json()["csrf_token"], token)
                ).status_code == 204
            await sign_in(owner, TARGET)

    run(exercise())


def test_logout_revokes_reserved_session_even_with_guest_cookie(
    identity_mail_settings, monkeypatch
):
    async def exercise():
        app = create_app(identity_mail_settings)
        async with (
            app.router.lifespan_context(app),
            client(app) as owner,
            client(app) as guest_browser,
        ):
            account, original = await setup_account(app, FIRST_EMAIL)
            csrf = await sign_in(owner)
            original_auth = owner.cookies.get("rea_session")
            publish = profile.publish_security_change
            reserved, resume = asyncio.Event(), asyncio.Event()

            async def hold_reservation(*args):
                reserved.set()
                await resume.wait()
                await publish(*args)

            with monkeypatch.context() as patch:
                patch.setattr(profile, "publish_security_change", hold_reservation)
                switching = asyncio.create_task(change_password(owner, csrf))
                try:
                    await asyncio.wait_for(reserved.wait(), timeout=5)
                    guest_csrf = await guest(guest_browser)
                    guest_cookie = guest_browser.cookies.get("rea_guest")
                    combined = {"Cookie": f"rea_session={original_auth}; rea_guest={guest_cookie}"}
                    rejected = await guest_browser.post(
                        PATH + "/logout",
                        json={},
                        headers={**ORIGIN, **combined, "X-CSRF-Token": guest_csrf},
                    )
                    assert rejected.json()["code"] == "CSRF_FAILED"
                    wrong_origin = await guest_browser.post(
                        PATH + "/logout",
                        json={},
                        headers={**combined, "Origin": "http://example.com", "X-CSRF-Token": csrf},
                    )
                    assert wrong_origin.status_code == 403
                    signed_out = await guest_browser.post(
                        PATH + "/logout",
                        json={},
                        headers={**ORIGIN, **combined, "X-CSRF-Token": csrf},
                    )
                    assert signed_out.status_code == 204
                    assert len(signed_out.headers.get_list("set-cookie")) == 2
                finally:
                    resume.set()
                    result = await switching

            assert result.status_code == 401
            assert (await change_password(owner, csrf)).status_code == 401
            bootstrap = await owner.post(PATH + "/bootstrap", json={}, headers=ORIGIN)
            assert bootstrap.json()["kind"] == "guest"
            async with app.state.db_sessions.begin() as db:
                state = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account)
                assert state.applied_change_id == original and state.pending_change_id is not None
                session = await one(
                    db,
                    "SELECT revoked_at FROM auth_sessions WHERE token_hash = :digest",
                    digest=token_digest(original_auth),
                )
                assert session.revoked_at is not None

    run(exercise())


def test_confirmation_session_expires_while_waiting_for_email_lock(
    identity_mail_settings, monkeypatch
):
    deliveries = capture_mail(monkeypatch)

    async def exercise():
        app = create_app(identity_mail_settings)
        async with (
            app.router.lifespan_context(app),
            app.state.queue.open_async(),
            client(app) as owner,
            client(app) as other,
        ):
            account, original = await setup_account(app, FIRST_EMAIL)
            csrf = await sign_in(owner)
            await sign_in(other)
            worker = await app.state.queue.job_manager.register_worker()
            assert (await request_email(owner, csrf)).status_code == 202
            operation, token = await deliver_link(app, worker, deliveries)
            sessions = app.state.db_sessions
            digest = token_digest(owner.cookies.get("rea_session"))
            async with sessions.begin() as db:
                expiry = await one(
                    db,
                    """
                    UPDATE auth_sessions SET expires_at = statement_timestamp() + interval '2 sec'
                    WHERE token_hash = :digest RETURNING expires_at
                    """,
                    digest=digest,
                )
            trying_lock = asyncio.Event()
            lock_email = profile.lock_email

            async def wait_on_address(db, email):
                trying_lock.set()
                await lock_email(db, email)

            with monkeypatch.context() as patch:
                patch.setattr(profile, "lock_email", wait_on_address)
                async with sessions.begin() as blocker:
                    await lock_email(blocker, TARGET)
                    confirming = asyncio.create_task(confirm(owner, csrf, token))
                    await asyncio.wait_for(trying_lock.wait(), timeout=5)
                    await execute(
                        blocker,
                        """
                        SELECT pg_sleep(greatest(0, extract(epoch FROM
                            (CAST(:expiry AS timestamptz) - clock_timestamp()))))
                        """,
                        expiry=expiry.expires_at,
                    )
                denied = await confirming

            assert denied.status_code == 401
            assert (await other.get(PATH + "/me")).json()["email"] == FIRST_EMAIL
            async with sessions.begin() as db:
                state = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account)
                assert state.pending_change_id is None and state.applied_change_id == original
                token_row = await one(
                    db, "SELECT used_at FROM account_tokens WHERE id = :id", id=operation
                )
                assert token_row.used_at is None

    run(exercise())


def test_email_resend_replaces_token_and_password_change_revokes_it(
    identity_mail_settings, monkeypatch
):
    deliveries = capture_mail(monkeypatch)

    async def exercise():
        app = create_app(identity_mail_settings)
        async with (
            app.router.lifespan_context(app),
            app.state.queue.open_async(),
            client(app) as owner,
        ):
            account, _ = await setup_account(app, FIRST_EMAIL)
            csrf = await sign_in(owner)
            worker = await app.state.queue.job_manager.register_worker()
            assert (await request_email(owner, csrf)).status_code == 202
            _, old_token = await deliver_link(app, worker, deliveries)
            assert (await request_email(owner, csrf)).status_code == 202
            active_operation, latest = await deliver_link(app, worker, deliveries)
            assert old_token != latest
            assert (await confirm(owner, csrf, old_token)).status_code == 422
            assert (await change_password(owner, csrf)).status_code == 204
            new_csrf = await sign_in(owner, password=NEW_PASSWORD)
            denied = await confirm(owner, new_csrf, latest)
            assert denied.json()["code"] == "INVALID_OR_EXPIRED_TOKEN"
            async with app.state.db_sessions.begin() as db:
                state = await one(db, "SELECT * FROM accounts WHERE id = :id", id=account)
                assert state.email == FIRST_EMAIL
                assert state.pending_change_id is None and state.security_version == 1
                token = await one(
                    db, "SELECT * FROM account_tokens WHERE id = :id", id=active_operation
                )
                assert token.revoked_at is not None and token.used_at is None

    run(exercise())
