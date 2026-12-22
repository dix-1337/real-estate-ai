import asyncio
from collections import Counter

from alembic import command
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from real_estate_ai.infrastructure.database import database_loop_factory
from real_estate_ai.main import create_app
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
