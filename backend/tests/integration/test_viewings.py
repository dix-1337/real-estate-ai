import asyncio
import json
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import text
from test_catalog import PhotoStore

from real_estate_ai.infrastructure.database import database_loop_factory
from real_estate_ai.main import create_app
from real_estate_ai.modules.properties.demo import demo_id, listing, seed_properties

ADMIN = "admin/properties"
FAVORITES = "account/favorites"
VIEW = "requests/viewings"


@pytest.fixture
def viewing_app(database, migration_config):
    command.upgrade(migration_config, "head")
    return create_app(database)


def test_stale_auth_cookie_allows_only_a_revalidated_guest(viewing_app, business_client):
    async def exercise_guest(app):
        async with (
            app.router.lifespan_context(app),
            business_client(app, "client") as client,
            business_client(app) as guest,
        ):
            sessions = app.state.db_sessions
            await seed_properties(sessions, PhotoStore())
            auth_cookie = client.cookies["rea_session"]
            account_csrf = client.headers["X-CSRF-Token"]
            guest.cookies.set("rea_session", auth_cookie)
            body = {
                "property_id": str(demo_id(0)),
                "contact_name": "Алексей",
                "email": "visitor@example.com",
                "idempotency_key": str(uuid4()),
            }
            # An active account always takes precedence over a stray guest cookie.
            assert (await guest.post(VIEW, json=body)).status_code == 403
            assert (await client.post("auth/logout", json={})).status_code == 204
            context = (await guest.post("auth/bootstrap", json={})).json()
            assert context["kind"] == "guest" and guest.cookies["rea_session"] == auth_cookie
            assert (await guest.get("account/requests")).status_code == 401
            assert (await guest.get("assistant/conversations")).status_code == 401
            rejected = await guest.post(VIEW, json=body, headers={"X-CSRF-Token": account_csrf})
            assert rejected.status_code == 403 and rejected.json()["code"] == "CSRF_FAILED"
            guest.headers["X-CSRF-Token"] = context["csrf_token"]
            assert (await guest.post(VIEW, json=body)).status_code == 201
            response = await guest.post(
                "assistant/messages", json={"request_id": str(uuid4()), "message": "Привет"}
            )
            assert response.status_code == 200
            events = [
                json.loads(s[6:]) for s in response.text.splitlines() if s.startswith("data: ")
            ]
            assert events[-1]["type"] == "completed"
            dialog = "assistant/conversations/" + events[0]["conversation_id"]
            assert (await guest.get(dialog)).status_code == 200
            async with sessions() as db:
                owner = (
                    await db.execute(text("SELECT account_id, guest_id FROM viewing_requests"))
                ).one()
                assert owner.account_id is None and owner.guest_id is not None
                assert (
                    await db.scalar(text("SELECT session_id FROM ai_conversations"))
                    == owner.guest_id
                )

    asyncio.run(exercise_guest(viewing_app), loop_factory=database_loop_factory)


def test_actions_reject_unexpected_bodies_before_mutating(viewing_app, business_client):
    async def exercise_actions(app):
        async with app.router.lifespan_context(app), business_client(app, "client") as client:
            await seed_properties(app.state.db_sessions, PhotoStore())
            favorite = f"{FAVORITES}/{demo_id(0)}"
            headers = {"Content-Type": "application/json"}
            for content, expected in ((b"{", 400), (b"[1]", 422), (b'{"ignored":true}', 422)):
                response = await client.put(favorite, content=content, headers=headers)
                assert response.status_code == expected
                assert response.headers["content-type"] == "application/problem+json"
                assert (await client.get(FAVORITES)).json() == []
            assert (await client.put(favorite, json={})).status_code == 204
            denied = await client.request("DELETE", favorite, json={"ignored": True})
            assert denied.status_code == 422 and len((await client.get(FAVORITES)).json()) == 1
            assert (await client.delete(favorite, headers=headers)).status_code == 204
            assert (await client.get(FAVORITES)).json() == []

    asyncio.run(exercise_actions(viewing_app), loop_factory=database_loop_factory)


def test_guest_viewing_retry_after_tracks_the_rolling_window(viewing_app, business_client):
    async def exercise_limit(app):
        async with app.router.lifespan_context(app), business_client(app) as guest:
            await seed_properties(app.state.db_sessions, PhotoStore())

            def request(index):
                return {
                    "property_id": str(demo_id(index)),
                    "contact_name": "Алексей",
                    "email": "visitor@example.com",
                    "idempotency_key": str(uuid4()),
                }

            first = request(0)
            assert (await guest.post(VIEW, json=first)).status_code == 201
            for i in range(1, 5):
                assert (await guest.post(VIEW, json=request(i))).status_code == 201
            assert (await guest.post(VIEW, json=first)).status_code == 200
            async with app.state.db_sessions.begin() as db:
                await db.execute(
                    text("""
                        UPDATE viewing_requests SET created_at=now() - interval '30 minutes'
                        WHERE property_id=:id
                    """),
                    {"id": demo_id(0)},
                )
            next_request = request(5)
            limited = await guest.post(VIEW, json=next_request)
            assert limited.status_code == 429 and limited.json()["code"] == "RATE_LIMIT_EXCEEDED"
            assert 1790 <= int(limited.headers["Retry-After"]) <= 1800
            async with app.state.db_sessions.begin() as db:
                assert await db.scalar(text("SELECT count(*) FROM viewing_requests")) == 5
                await db.execute(
                    text("""
                        UPDATE viewing_requests SET created_at=now() - interval '1 hour'
                        WHERE property_id=:id
                    """),
                    {"id": demo_id(0)},
                )
            assert (await guest.post(VIEW, json=next_request)).status_code == 201

    asyncio.run(exercise_limit(viewing_app), loop_factory=database_loop_factory)


def test_access_lifecycle_and_deduplication(database, migration_config, business_client):
    command.upgrade(migration_config, "head")
    asyncio.run(exercise(database, business_client), loop_factory=database_loop_factory)


async def exercise(settings, open_session):
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        open_session(app) as guest,
        open_session(app, "client") as client,
        open_session(app, "client") as other,
        open_session(app, "admin") as admin,
        open_session(app, "agent") as agent,
    ):
        sessions = app.state.db_sessions
        app.state.storage = PhotoStore()
        await seed_properties(sessions, app.state.storage)
        data = listing(0)[0].model_dump()
        for actor in (guest, client, agent):
            expected = 401 if actor == guest else 403
            assert (await actor.post(ADMIN, json=data)).status_code == expected
            assert (await actor.get("admin/requests")).status_code == expected
        assert (await guest.get(FAVORITES)).status_code == 401
        assert (await admin.get(FAVORITES)).status_code == 403
        assert (await admin.get(ADMIN + "/media/1")).status_code == 200
        assert (await guest.get(ADMIN + "/media/1")).status_code == 401
        denied = await admin.post(ADMIN, json=data, headers={"X-CSRF-Token": "bogus"})
        assert denied.status_code == 403
        assert (await admin.post(ADMIN, json=data | {"status": "active"})).status_code == 422
        draft = await admin.post(ADMIN, json=data)
        assert draft.status_code == 201 and draft.json()["status"] == "draft"
        key = draft.json()["id"]
        url, favorite = f"{ADMIN}/{key}", f"{FAVORITES}/{key}"
        assert (await guest.get(f"properties/{key}")).status_code == 404
        assert (await client.put(favorite, json={})).status_code == 409
        edits = await asyncio.gather(
            *[admin.put(url, json=data | {"version": 1, "price": n}) for n in (1500, 1700)]
        )
        assert sorted(r.status_code for r in edits) == [200, 409]
        assert (await admin.get(ADMIN)).json()["total"] == 201

        async def change(version, status):
            return await admin.post(url + "/status", json={"version": version, "status": status})

        assert (await change(2, "archived")).status_code == 409
        assert (await change(2, "active")).status_code == 200
        assert (await change(3, "sold")).status_code == 409
        for _ in range(2):
            assert (await client.put(favorite, json={})).status_code == 204
        saved = await client.get(FAVORITES)
        assert saved.headers["cache-control"] == "private, no-store"
        assert len(saved.json()) == 1 and saved.json()[0]["listing"]["id"] == key
        assert (await other.get(FAVORITES)).json() == []
        body = {
            "property_id": key,
            "contact_name": "Алексей",
            "email": "visitor@example.com",
            "idempotency_key": str(uuid4()),
        }
        assert (await admin.post(VIEW, json=body)).status_code == 403
        assert (await agent.post(VIEW, json=body)).status_code == 403
        assert (await client.post(VIEW, json=body | {"email": "invalid"})).status_code == 422
        assert (await client.post(VIEW, json=body | {"account_id": key})).status_code == 422
        assert (await guest.post(VIEW, json=body)).status_code == 201
        created = await asyncio.gather(*(client.post(VIEW, json=body) for _ in range(2)))
        assert sorted(r.status_code for r in created) == [200, 201]
        assert created[0].json() == created[1].json()
        changed = await client.post(VIEW, json=body | {"phone": "+375291234567"})
        assert changed.json()["code"] == "IDEMPOTENCY_CONFLICT"
        duplicate = await client.post(VIEW, json=body | {"idempotency_key": str(uuid4())})
        assert duplicate.json()["code"] == "VIEWING_EXISTS"
        viewing = created[0].json()["id"]
        assert (await other.get("account/requests")).json() == []
        assert len((await client.get("account/requests")).json()) == 1
        cancel = f"account/requests/{viewing}/cancel"
        assert (await other.post(cancel, json={})).status_code == 404
        status = f"admin/requests/{viewing}/status"
        assert (await admin.post(status, json={"status": "in_progress"})).status_code == 200
        assert (await client.post(cancel, json={})).json()["status"] == "cancelled"
        assert (await admin.post(status, json={"status": "completed"})).status_code == 409
        assert (await change(3, "inactive")).status_code == 200
        assert (await change(4, "archived")).status_code == 200
        assert (await change(5, "active")).status_code == 409
        assert (await other.post(VIEW, json=body)).json()["code"] == "PROPERTY_NOT_AVAILABLE"
        assert (await client.post(VIEW, json=body)).json()["id"] == viewing
        assert (await client.get(FAVORITES)).json() == [{"property_id": key, "listing": None}]
        assert (await client.request("DELETE", favorite, json={})).status_code == 204
        assert (await client.get(FAVORITES)).json() == []
        assert (await admin.get("admin/requests")).json()["total"] == 2
        conflict = await asyncio.gather(
            *[
                other.post(
                    VIEW,
                    json=body | {"property_id": str(demo_id(1)), "idempotency_key": str(uuid4())},
                )
                for _ in range(2)
            ]
        )
        assert sorted(r.status_code for r in conflict) == [201, 409]
        async with sessions() as db:
            assert (
                await db.scalar(
                    text("SELECT count(*) FROM security_audit WHERE action='viewing_created'")
                )
                == 3
            )
