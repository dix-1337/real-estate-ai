import asyncio
from uuid import uuid4

from alembic import command
from sqlalchemy import text
from test_catalog import PhotoStore

from real_estate_ai.infrastructure.database import database_loop_factory
from real_estate_ai.main import create_app
from real_estate_ai.modules.properties.demo import demo_id, listing, seed_properties

ADMIN = "admin/properties"
FAVORITES = "account/favorites"
VIEW = "requests/viewings"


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
