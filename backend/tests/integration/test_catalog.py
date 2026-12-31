import asyncio
from collections import Counter

from alembic import command
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from real_estate_ai.infrastructure.database import database_loop_factory
from real_estate_ai.main import create_app
from real_estate_ai.modules.identity import rate_limits
from real_estate_ai.modules.properties.demo import demo_id, listing, seed_properties
from real_estate_ai.modules.properties.public import CatalogQuery, search
from real_estate_ai.modules.properties.writes import replace_photos

PATH = "/api/v1/properties"


class PhotoStore:
    def __init__(self):
        self.items = {}

    async def upload(self, key, data, *, content_type):
        assert content_type == "image/webp" and data[8:12] == b"WEBP"
        self.items[key] = data

    async def download(self, key):
        return self.items[key]


def test_admin_previews_have_separate_bounded_quota(
    database, migration_config, business_client, monkeypatch
):
    command.upgrade(migration_config, "head")

    async def exercise_media():
        app = create_app(database)
        async with (
            app.router.lifespan_context(app),
            business_client(app, "admin") as admin,
            business_client(app, "client") as client,
        ):
            store = app.state.storage = PhotoStore()
            sessions = app.state.db_sessions
            await seed_properties(sessions, store)
            async with sessions() as db:
                now = await rate_limits.server_time(db)

            async def fixed_time(db):
                return now

            # Keep all requests in the same fixed window, including at a minute boundary.
            monkeypatch.setattr(rate_limits, "server_time", fixed_time)
            path = "admin/properties/media/10"
            assert (await client.get(path)).status_code == 403
            preview = await admin.get(path)
            assert (
                preview.status_code == 200
                and preview.headers["cache-control"] == "private, no-store"
            )
            async with sessions.begin() as db:
                assert (
                    await db.scalar(text("SELECT count FROM rate_limits WHERE scope='api.peer'"))
                    == 2
                )
                updated = await db.execute(
                    text("UPDATE rate_limits SET count=199 WHERE scope='media.session' AND count=1")
                )
                assert updated.rowcount == 1
            assert (await admin.get(path)).status_code == 200
            exhausted = await admin.get(path)
            assert exhausted.status_code == 429 and int(exhausted.headers["Retry-After"]) > 0
            saved = await admin.post("admin/properties", json=listing(0)[0].model_dump())
            assert saved.status_code == 201
            async with sessions() as db:
                assert (
                    await db.scalar(
                        text("SELECT sum(count) FROM rate_limits WHERE scope='api.session'")
                    )
                    == 2
                )

    asyncio.run(exercise_media(), loop_factory=database_loop_factory)


def test_admin_json_obeys_property_types(database, migration_config, business_client):
    command.upgrade(migration_config, "head")

    async def exercise_admin():
        app = create_app(database)
        async with app.router.lifespan_context(app), business_client(app, "admin") as admin:
            await seed_properties(app.state.db_sessions, PhotoStore())
            fields = listing(0)[0].model_dump()
            path = "admin/properties"
            for key, wrong in {
                "price": True,
                "area": True,
                "photos": [True],
                "furnished": 1,
                "rooms": "2",
                "floor": True,
                "floors": "10",
                "balcony": "false",
            }.items():
                result = await admin.post(path, json=fields | {key: wrong})
                assert result.status_code == 422, key
            assert (await admin.get(path)).json()["total"] == 200
            draft = await admin.post(path, json=fields | {"area": 45, "furnished": False})
            assert draft.status_code == 201
            edit = path + "/" + draft.json()["id"]
            rejected = await admin.put(edit, json=fields | {"version": True})
            assert rejected.status_code == 422
            transition = edit + "/status"
            invalid = await admin.post(transition, json={"version": True, "status": "active"})
            assert invalid.status_code == 422
            success = await admin.post(transition, json={"version": 1, "status": "active"})
            assert success.status_code == 200 and success.json()["area"] == 45

    asyncio.run(exercise_admin(), loop_factory=database_loop_factory)


def test_catalog_on_existing_identity_database(database, migration_config):
    command.upgrade(migration_config, "0005")
    command.upgrade(migration_config, "head")
    asyncio.run(exercise(database), loop_factory=database_loop_factory)


async def exercise(settings):
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client,
    ):
        sessions = app.state.db_sessions
        storage = app.state.storage = PhotoStore()
        assert await seed_properties(sessions, storage) == 200
        assert len(storage.items) == len(set(storage.items.values())) == 73
        response = await client.get(PATH)
        assert response.status_code == 200, response.text
        page = response.json()
        assert page["total"] == 188 and len(page["items"]) == 12
        first = page["items"][0]
        assert first["id"] == str(demo_id(0))
        assert not {"storage_key", "status", "version"} & first.keys()
        assert (await client.get(f"{PATH}/{demo_id(0)}")).json() == first
        photo_url = f"{PATH}/{demo_id(0)}/photos/{first['photos'][0]}"
        image = await client.get(photo_url)
        assert image.content[8:12] == b"WEBP" and "no-store" in image.headers["cache-control"]
        assert (await client.get(f"{PATH}/{demo_id(0)}/photos/4")).status_code == 404
        for index in range(188, 200):
            url = f"{PATH}/{demo_id(index)}"
            assert (await client.get(url)).status_code == 404
            assert (
                await client.get(url + f"/photos/{listing(index)[0].photos[0]}")
            ).status_code == 404
        filters = {
            "deal": "rent",
            "kind": "apartment",
            "district": "Центральный",
            "rooms": 2,
            "price_min": 1450,
            "price_max": 1450,
            "area_min": first["area"],
            "area_max": first["area"],
        }
        assert (await client.get(PATH, params=filters)).json()["items"] == [first]
        for params in (
            {"sort": "id"},
            {"deal": "invalid"},
            {"page": 0},
            {"size": 500},
            {"price_min": 10, "price_max": 9},
            {"status": "draft"},
        ):
            assert (await client.get(PATH, params=params)).status_code == 422
        result = await client.get(PATH, params={"size": 48, "sort": "price_asc", "parking": False})
        prices = [item["price"] for item in result.json()["items"]]
        assert prices == sorted(prices) and prices
        assert all(item["parking"] is False for item in result.json()["items"])
        assert (await client.get(PATH, params={"page": 40})).json()["total"] == 188
        async with sessions.begin() as db:
            # Original v1 records, a manual revision and a custom gallery respectively.
            await replace_photos(db, demo_id(1), [4, 6, 8])
            await replace_photos(db, demo_id(2), [2, 8, 3])
            await db.execute(
                text("UPDATE properties SET version=2 WHERE id=:id"), {"id": demo_id(2)}
            )
            await replace_photos(db, demo_id(3), [7, 2, 1])
            page = await search(db, CatalogQuery(size=48), prefer=["balcony"])
            assert page.items[0].balcony
            counts = Counter(listing(i)[0].district for i in range(188))
            assert len(counts) == 9
            await db.execute(
                text("UPDATE properties SET status='inactive' WHERE id=:id"), {"id": demo_id(0)}
            )
        assert await seed_properties(sessions, storage) == 0
        assert (await client.get(PATH)).json()["total"] == 187
        assert (await client.get(photo_url)).status_code == 404
        for i, photos in (
            (1, listing(1)[0].photos),
            (2, [2, 8, 3]),
            (3, [7, 2, 1]),
            (4, listing(4)[0].photos),
        ):
            assert (await client.get(f"{PATH}/{demo_id(i)}")).json()["photos"] == photos
