import asyncio
import json
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from real_estate_ai.infrastructure.database import create_database_engine, database_loop_factory
from real_estate_ai.modules.knowledge_base import public
from real_estate_ai.modules.knowledge_base.weights import MODEL_ID


def test_retrieval_respects_publication_and_vector_space(database, migration_config, monkeypatch):
    command.upgrade(migration_config, "head")

    async def fixed_vector(question, *, query):
        assert query and question
        return [1.0] + [0.0] * 383

    monkeypatch.setattr(public, "embed", fixed_vector)
    asyncio.run(exercise(database), loop_factory=database_loop_factory)


async def exercise(settings):
    engine = create_database_engine(settings)
    try:
        sessions = async_sessionmaker(engine)
        match = uuid4()
        statement = text("""
            INSERT INTO knowledge_chunks
                (id, topic, title, version, category, source, body, checked_on, model, embedding,
                published, processed)
            VALUES (:id, :topic, 'Просмотр квартиры', 1, 'agency', 'test', 'Имя и почта',
                current_date, :model, CAST(:embedding AS vector), :published, :processed)
        """)
        defaults = {
            "id": match,
            "topic": "viewing",
            "model": MODEL_ID,
            "embedding": json.dumps([1] + [0] * 383),
            "published": True,
            "processed": True,
        }
        async with sessions.begin() as db:
            await db.execute(
                statement,
                [
                    defaults,
                    defaults | {"id": uuid4(), "topic": "v2", "model": "other"},
                    defaults | {"id": uuid4(), "topic": "archived", "published": False},
                    defaults
                    | {
                        "id": uuid4(),
                        "topic": "pending",
                        "published": False,
                        "processed": False,
                        "embedding": None,
                    },
                ],
            )
        with pytest.raises(IntegrityError):
            async with sessions.begin() as db:
                await db.execute(
                    statement, defaults | {"id": uuid4(), "topic": "broken", "processed": False}
                )
        result = await public.retrieve(sessions, "Как записаться на просмотр?")
        assert [source.id for source in result] == [match]
        assert await public.retrieve(sessions, "Какая комиссия агентства?") == []
        async with sessions.begin() as db:
            await db.execute(
                text("UPDATE knowledge_chunks SET published=false WHERE id=:id"), {"id": match}
            )
            assert not await public.published_sources(db, [match])
        assert not await public.retrieve(sessions, "просмотр квартиры")
    finally:
        await engine.dispose()
