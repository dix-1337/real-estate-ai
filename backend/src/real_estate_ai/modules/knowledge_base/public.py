"""Retrieve only processed, published evidence from the configured vector space."""

import json
import re
from datetime import date
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from .embeddings import embed
from .weights import MODEL_ID


class RetrievalUnavailable(Exception):
    pass


class Source(BaseModel):
    id: UUID
    title: str
    source: str
    url: str | None
    checked_on: date
    body: str


# Preserve semantic paraphrases while requiring stronger evidence for specific local claims.
MISSING = re.compile(
    r"комисси|ипотек|документ|гаранти|юридич|налог|нотари|процент|кредит|курс валют"
    r"|школ|садик|детск\w* сад|преступ|безопасн|рейтинг|эколог|цен[аыу] за метр"
    r"|график работы|часы работы|адрес офиса|выходн\w* агентств|лицензи"
    r"|когда (?:откры|закры)|время работы|как связаться|телефон агентст|адрес агентст"
    r"|правила показ[ао]|сколько стоит|стоимость парковки|тариф",
    re.I,
)

RETRIEVE = text("""
    WITH terms AS (
        SELECT to_tsquery('simple', string_agg(quote_literal(t), ' | ')) AS query
        FROM unnest(tsvector_to_array(to_tsvector('russian', :question))) t
        WHERE char_length(t) > 2 AND t NOT IN ('район', 'минск', 'расскаж', 'подскаж')
    ), candidates AS (
        SELECT k.id, k.title, k.source, k.url, k.checked_on, k.body, k.category,
               1 - (k.embedding <=> CAST(:embedding AS vector)) AS similarity,
               coalesce(ts_rank(k.fts, terms.query), 0) AS lexical
        FROM knowledge_chunks k CROSS JOIN terms
        WHERE k.published AND k.processed AND k.model=:model AND k.checked_on <= current_date
    )
    SELECT * FROM candidates
    WHERE similarity >= 0.79 AND (lexical > 0 OR similarity >= 0.855)
    ORDER BY similarity + least(lexical, 0.5) * 0.12 DESC, id LIMIT 4
""")


async def retrieve(sessions: async_sessionmaker[AsyncSession], question: str) -> list[Source]:
    question = question.strip()[:600]
    if not question or MISSING.search(question):
        return []
    try:
        vector = await embed(question, query=True)
    except Exception:
        raise RetrievalUnavailable from None
    async with sessions() as db:
        rows = (
            (
                await db.execute(
                    RETRIEVE,
                    {
                        "question": question,
                        "embedding": json.dumps(vector, allow_nan=False),
                        "model": MODEL_ID,
                    },
                )
            )
            .mappings()
            .all()
        )
    if not rows:
        return []
    best = rows[0]
    # Do not substitute a different district just because the questions sound similar.
    if best.category == "district" and best.lexical <= 0:
        return []
    return [Source.model_validate(best)]


async def published_sources(db: AsyncSession, ids: list[UUID]) -> dict[UUID, Source]:
    if not ids:
        return {}
    rows = (
        await db.execute(
            text("""
        SELECT id, title, source, url, checked_on, body FROM knowledge_chunks
        WHERE id=ANY(:ids) AND published AND processed AND checked_on <= current_date
        AND model=:model
    """),
            {"ids": ids, "model": MODEL_ID},
        )
    ).mappings()
    return {row.id: Source.model_validate(row) for row in rows}
