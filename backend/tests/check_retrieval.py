"""Focused smoke against the local, seeded E5 index. Run after real_estate_ai.demo."""

import asyncio

from sqlalchemy.ext.asyncio import async_sessionmaker

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import create_database_engine, database_loop_factory
from real_estate_ai.modules.knowledge_base.corpus import ARTICLES
from real_estate_ai.modules.knowledge_base.public import retrieve

CASES = {
    "Как записаться на просмотр?": "apply",
    "Как отменить уже отправленную заявку?": "cancel",
    "Какие правила агентства?": "agency",
    "Как сохранить квартиру в избранное?": "favorites",
    "Разрешена ли аренда с домашними животными?": "pets",
    "Какая валюта цен?": "currency",
    "Где в Минске музей валунов?": "pervomajskij",
    "Что есть в Центральном районе?": "centralnyj",
    "Расскажи о Фрунзенском районе": "frunzenskij",
    "Сколько школ в Первомайском районе?": None,
    "Какая комиссия агентства?": None,
    "Сколько стоит парковка в Центральном районе?": None,
    "Как связаться с агентством?": None,
    "Когда открыто агентство?": None,
    "Какие правила показа жилья?": None,
    "Расскажи о Первомайском районе": "pervomajskij",
    "Сколько звёзд на небе?": None,
}


async def main():
    engine = create_database_engine(Settings.from_environment())
    try:
        topics = {article.title: article.topic for article in ARTICLES}
        sessions = async_sessionmaker(engine)
        failed = []
        for question, expected in CASES.items():
            sources = await retrieve(sessions, question)
            found = topics[sources[0].title] if sources else None
            if found != expected:
                failed.append((question, expected, found))
        print(f"E5 + pgvector + FTS: {len(CASES) - len(failed)}/{len(CASES)}")
        if failed:
            raise AssertionError(failed)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main(), loop_factory=database_loop_factory)
