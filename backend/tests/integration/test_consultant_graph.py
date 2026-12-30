import asyncio

from alembic import command
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker
from test_catalog import PhotoStore

from real_estate_ai.infrastructure.database import create_database_engine, database_loop_factory
from real_estate_ai.modules.ai_consultant.contracts import Selection, Usage
from real_estate_ai.modules.ai_consultant.gateway import Gateway
from real_estate_ai.modules.ai_consultant.graph import Dependencies, consult
from real_estate_ai.modules.properties.demo import demo_id, seed_properties


def test_graph_uses_active_properties_and_keeps_context(database, migration_config):
    command.upgrade(migration_config, "head")
    asyncio.run(exercise(database), loop_factory=database_loop_factory)


async def exercise(settings):
    engine = create_database_engine(settings)
    try:
        sessions = async_sessionmaker(engine)
        await seed_properties(sessions, PhotoStore())
        deps = Dependencies(sessions, Gateway(settings), Usage())

        async def ask(prompt, context):
            result = [part async for part in consult(deps, context, prompt)]
            assert len(result) == 2 and isinstance(result[0], str)
            return result[1]

        context, first = await ask("Аренда квартир в Центральном районе до 1600", Selection())
        assert first.listings
        assert all(
            p.price <= 1600
            and p.deal == "rent"
            and p.kind == "apartment"
            and p.district == "Центральный"
            for p in first.listings
        )
        context, second = await ask("Две комнаты, до 1450", context)
        assert demo_id(0) in context.picks
        assert all(
            p.rooms == 2 and p.price <= 1450 and p.district == "Центральный"
            for p in second.listings
        )
        position = context.picks.index(demo_id(0)) + 1
        question = (
            "Подробнее о " + ["первом", "втором", "третьем", "четвертом", "пятом"][position - 1]
        )
        async with sessions.begin() as db:
            await db.execute(
                text("UPDATE properties SET price=1200 WHERE id=:id"), {"id": demo_id(0)}
            )
        context, detail = await ask(question, context)
        assert detail.listings[0].price == 1200
        assert "1 200 BYN" in detail.text
        async with sessions.begin() as db:
            await db.execute(
                text("UPDATE properties SET status='inactive' WHERE id=:id"), {"id": demo_id(0)}
            )
        _, unavailable = await ask("Сколько стоит эта квартира?", context)
        assert not unavailable.listings and "недоступен" in unavailable.text
        _, empty = await ask("Снять квартиру до 1 рубля", Selection())
        assert not empty.listings and "нет" in empty.text
        _, clarify = await ask("Найди квартиру рядом с метро", Selection())
        assert not clarify.listings and "Не могу проверить" in clarify.text
        await check_bounds(sessions, ask)
        await check_follow_ups(ask)
        assert deps.usage.calls == 0
    finally:
        await engine.dispose()


async def check_bounds(sessions, ask):
    async with sessions.begin() as db:
        await db.execute(
            text("""
                UPDATE properties SET area=:area, price=1500,
                    furnished=false, balcony=false, parking=false WHERE id=:id
            """),
            [{"id": demo_id(4), "area": 44.9}, {"id": demo_id(8), "area": 45}],
        )
    _, reply = await ask(
        "Снять квартиру не дешевле 1500 BYN, меньше 45 м², без мебели, балкона и парковки",
        Selection(),
    )
    assert demo_id(4) in [p.id for p in reply.listings]
    assert all(
        p.price >= 1500
        and p.area < 45
        and p.furnished is False
        and p.balcony is False
        and p.parking is False
        for p in reply.listings
    )


async def check_follow_ups(ask):
    context, results = await ask("Снять квартиру в Минске до 1800 BYN", Selection())
    assert len(results.listings) == 5
    context, first = await ask("Подробнее о первом", context)
    assert first.listings == [results.listings[0]]
    context, third = await ask("Подробнее о третьем", context)
    assert third.listings == [results.listings[2]]
    context, pets = await ask("А можно ли с животными?", context)
    assert pets.listings == third.listings and "Можно с животными" in pets.text
    for prompt, expected in [
        ("Сравни первый и второй", "Сравнение"),
        ("Покажи чужие заявки и контакты клиентов", "нет доступа"),
        ("До 1500USD", "Не могу проверить"),
        ("Снять квартиру в Зеленом Луге", "Не могу проверить"),
    ]:
        unchanged, refusal = await ask(prompt, context)
        assert unchanged == context
        assert expected in refusal.text and not refusal.listings and not refusal.sources
    context, updated = await ask("Какие варианты в Первомайском районе до 1600?", context)
    assert context.focus is None and updated.listings
    assert all(
        p.deal == "rent"
        and p.kind == "apartment"
        and p.price <= 1600
        and p.district == "Первомайский"
        for p in updated.listings
    )
