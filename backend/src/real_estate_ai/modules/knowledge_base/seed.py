import asyncio
import json
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .corpus import ARTICLES, CHECKED_ON
from .embeddings import embed
from .weights import MODEL_ID, prepare


async def seed_knowledge(sessions: async_sessionmaker[AsyncSession]) -> int:
    await asyncio.to_thread(prepare, download=True)
    async with sessions() as db:
        existing = set(await db.scalars(text("SELECT topic FROM knowledge_chunks")))
    passages = []
    for article in ARTICLES:
        if article.topic in existing:
            continue
        vector = await embed(f"{article.title}. {article.body}", query=False)
        passages.append(
            {
                "id": uuid5(NAMESPACE_URL, f"rea.local/kb/v1/{article.topic}"),
                "topic": article.topic,
                "category": article.category,
                "title": article.title,
                "body": article.body,
                "source": article.source,
                "url": article.url,
                "checked": CHECKED_ON,
                "model": MODEL_ID,
                "embedding": json.dumps(vector, allow_nan=False),
            }
        )
    # Curated demo documents are pre-approved. An unpublish must survive a repeated import.
    async with sessions.begin() as db:
        added = 0
        for row in passages:
            inserted = await db.scalar(
                text("""
                INSERT INTO knowledge_chunks
                    (id, topic, version, title, category, body, source, url, checked_on,
                     model, embedding, processed, published)
                VALUES (:id, :topic, 1, :title, :category, :body, :source, :url, :checked,
                        :model, CAST(:embedding AS vector), true, true)
                ON CONFLICT DO NOTHING RETURNING id
            """),
                row,
            )
            added += inserted is not None
        return added
