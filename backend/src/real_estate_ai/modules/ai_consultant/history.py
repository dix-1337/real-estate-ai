"""Conversations belong to one client or a short-lived guest/staff session."""

from dataclasses import asdict, dataclass
from datetime import datetime
from http import HTTPStatus
from typing import Literal, Self
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession

from real_estate_ai.config import Settings
from real_estate_ai.modules.ai_management import public as management
from real_estate_ai.modules.identity.access import Access
from real_estate_ai.modules.knowledge_base.public import published_sources
from real_estate_ai.modules.properties.public import active_snapshots
from real_estate_ai.problems import ApplicationError

from .contracts import Selection, Usage
from .gateway import redact
from .graph import Answer, facts

ROLES = ("client", "agent", "admin")
MISSING = (HTTPStatus.NOT_FOUND, "RESOURCE_NOT_FOUND")
LIVE = "(expires_at IS NULL OR expires_at > clock_timestamp())"


class Ask(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    message: str = Field(min_length=1, max_length=800)
    request_id: UUID
    conversation_id: UUID | None = None
    property_id: UUID | None = None

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if self.conversation_id and self.property_id:
            raise ValueError("A property can only be selected at the start of a conversation")
        # Preserve grouped prices copied from the catalogue verbatim for history and SSE.
        if any(
            not char.isprintable() and char not in "\r\n\t\u00a0\u202f" for char in self.message
        ):
            raise ValueError("Invalid message")
        return self


class Summary(BaseModel):
    id: UUID
    title: str
    updated_at: datetime


class Turn(BaseModel):
    request_id: UUID
    question: str
    created_at: datetime
    status: Literal["running", "completed", "failed"]
    mode: Literal["demo", "real"]
    answer: Answer | None


class Dialog(Summary):
    turns: list[Turn]
    has_earlier: bool


@dataclass
class Work:
    run: UUID
    conversation: UUID
    selection: Selection
    replay: Turn | None = None


def owner(auth: Access) -> tuple[str, UUID]:
    if auth.actor.role == "client":
        return "account_id", auth.actor.id
    return "session_id", auth.actor.session_id


async def owned(db: AsyncSession, auth: Access, uid: UUID) -> RowMapping:
    column, principal = owner(auth)
    row = (
        (
            await db.execute(
                text(f"""
        SELECT * FROM ai_conversations WHERE id=:id AND {column}=:principal AND {LIVE}
        FOR UPDATE
    """),
                {"id": uid, "principal": principal},
            )
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise ApplicationError(*MISSING)
    return row


async def summaries(auth: Access, page: int) -> list[Summary]:
    async with auth.transaction("client") as db:
        rows = (
            await db.execute(
                text("""
            SELECT id, title, updated_at FROM ai_conversations WHERE account_id=:user
            ORDER BY updated_at DESC, id LIMIT 30 OFFSET :offset
        """),
                {"user": auth.actor.id, "offset": (page - 1) * 30},
            )
        ).mappings()
        return [Summary.model_validate(row) for row in rows]


async def hydrate(db: AsyncSession, rows: list[RowMapping]) -> list[Turn]:
    status = await management.statuses(db, [r.id for r in rows])
    listings = await active_snapshots(db, [uid for r in rows for uid in r.listing_ids])
    sources = await published_sources(db, [uid for r in rows for uid in r.source_ids])
    turns = []
    for row in rows:
        stage, mode, requested_at = status[row.id]
        answer = None
        if stage == "completed":
            snapshots = [listings[uid] for uid in row.listing_ids if uid in listings]
            cards = [item for item, _ in snapshots]
            citations = [sources[uid] for uid in row.source_ids if uid in sources]
            body = row.answer
            if len(citations) != len(row.source_ids):
                body = "Источник больше не опубликован."
            if row.detail:
                if not cards:
                    body = "Объект больше недоступен."
                elif snapshots[0][1] > requested_at:
                    # Preserve the verified wording until the underlying listing changes.
                    body = facts(cards[0])
            elif len(cards) != len(row.listing_ids) or any(
                changed > requested_at for _, changed in snapshots
            ):
                # Showing renumbered cards would change the meaning of "the second one".
                # Showing edited offers could also contradict the original hard constraints.
                body = "Объявления изменились. Повторите поиск, чтобы обновить подборку."
                cards = []
            answer = Answer(text=body, listings=cards, sources=citations)
        turns.append(
            Turn(
                request_id=row.request_id,
                question=row.question,
                created_at=row.created_at,
                status=stage,
                mode=mode,
                answer=answer,
            )
        )
    return turns


async def history(auth: Access, uid: UUID, before: UUID | None) -> Dialog:
    async with auth.transaction(*ROLES, guests=True) as db:
        chat = await owned(db, auth, uid)
        cursor = ""
        if before is not None:
            cursor = """
                AND (created_at,id) < (
                    SELECT created_at,id FROM ai_turns
                    WHERE conversation_id=:id AND request_id=:before
                )
            """
        rows = (
            (
                await db.execute(
                    text(f"""
            SELECT * FROM ai_turns WHERE conversation_id=:id {cursor}
            ORDER BY created_at DESC, id DESC LIMIT 21
        """),
                    {"id": uid, "before": before},
                )
            )
            .mappings()
            .all()
        )
        return Dialog(
            id=uid,
            title=chat.title,
            updated_at=chat.updated_at,
            turns=await hydrate(db, list(reversed(rows[:20]))),
            has_earlier=len(rows) > 20,
        )


async def forget(auth: Access, uid: UUID) -> None:
    async with auth.transaction(*ROLES, guests=True) as db:
        await owned(db, auth, uid)
        pending = await db.scalar(
            text("""
            SELECT id FROM ai_turns WHERE conversation_id=:id AND answer IS NULL
            ORDER BY created_at DESC LIMIT 1
        """),
            {"id": uid},
        )
        if pending and (await management.statuses(db, [pending]))[pending][0] == "running":
            raise ApplicationError(HTTPStatus.CONFLICT, "AI_BUSY")
        await db.execute(text("DELETE FROM ai_conversations WHERE id=:id"), {"id": uid})


async def begin(auth: Access, settings: Settings, body: Ask) -> Work:
    # Old charges belong to earlier requests. A quota error must not roll them back.
    async with auth.sessions.begin() as db:
        await management.expire_stale(db)
    async with auth.transaction(*ROLES, guests=True) as db:
        reservation = await management.reserve(db, settings, auth.actor, body.request_id)
        if not reservation.created:
            turn = (
                (
                    await db.execute(
                        text("SELECT * FROM ai_turns WHERE id=:id"), {"id": reservation.id}
                    )
                )
                .mappings()
                .one_or_none()
            )
            if (
                not turn
                or turn.question != body.message
                or turn.focus_id != body.property_id
                or (None if turn.new_conversation else turn.conversation_id) != body.conversation_id
            ):
                raise ApplicationError(HTTPStatus.CONFLICT, "IDEMPOTENCY_CONFLICT")
            await owned(db, auth, turn.conversation_id)
            return Work(
                reservation.id, turn.conversation_id, Selection(), (await hydrate(db, [turn]))[0]
            )

        if body.conversation_id is None:
            await db.execute(text("DELETE FROM ai_conversations WHERE expires_at <= now()"))
            column, principal = owner(auth)
            uid = uuid4()
            selection = Selection(focus=body.property_id)
            if column == "session_id":
                # Ephemeral users have only a current thread, never a saved chat list.
                await db.execute(
                    text("DELETE FROM ai_conversations WHERE session_id=:id"), {"id": principal}
                )
            await db.execute(
                text(f"""
                INSERT INTO ai_conversations (id, {column}, title, expires_at, selection)
                VALUES (:id, :principal, :title,
                    CASE WHEN :temporary THEN now()+interval '24 hours' END, CAST(:state AS jsonb))
            """),
                {
                    "id": uid,
                    "principal": principal,
                    "title": redact(body.message)[:100],
                    "temporary": column == "session_id",
                    "state": selection.model_dump_json(),
                },
            )
        else:
            uid = body.conversation_id
            chat = await owned(db, auth, uid)
            selection = Selection.model_validate(chat.selection)
        # The conversation is locked. Preserve cursor order even after a clock correction.
        # Snapshot freshness still uses the original reservation time.
        await db.execute(
            text("""
            INSERT INTO ai_turns
                (id, conversation_id, request_id, new_conversation, question, focus_id, created_at)
            SELECT :id, :uid, :key, :new, :message, :focus,
                   greatest(now(), max(created_at) + interval '1 microsecond')
            FROM ai_turns WHERE conversation_id=:uid
        """),
            {
                "id": reservation.id,
                "uid": uid,
                "key": body.request_id,
                "new": body.conversation_id is None,
                "message": body.message,
                "focus": body.property_id,
            },
        )
        return Work(reservation.id, uid, selection)


async def complete(
    auth: Access, work: Work, selection: Selection, answer: Answer, usage: Usage
) -> Turn:
    async with auth.transaction(*ROLES, guests=True) as db:
        await owned(db, auth, work.conversation)
        await management.finish(db, work.run, success=True, **asdict(usage))
        await db.execute(
            text("""
            UPDATE ai_conversations
            SET selection=CAST(:state AS jsonb), updated_at=clock_timestamp(),
                expires_at=CASE WHEN session_id IS NOT NULL THEN now()+interval '24 hours' END
            WHERE id=:uid
        """),
            {"uid": work.conversation, "state": selection.model_dump_json()},
        )
        row = (
            (
                await db.execute(
                    text("""
            UPDATE ai_turns SET answer=:body, listing_ids=CAST(:listings AS uuid[]),
                source_ids=CAST(:sources AS uuid[]), detail=:detail
            WHERE id=:id RETURNING *
        """),
                    {
                        "id": work.run,
                        "body": answer.text,
                        "listings": [item.id for item in answer.listings],
                        "sources": [s.id for s in answer.sources],
                        "detail": bool(selection.focus and answer.listings),
                    },
                )
            )
            .mappings()
            .one()
        )
        return (await hydrate(db, [row]))[0]


async def fail(auth: Access, work: Work, usage: Usage) -> None:
    async with auth.sessions.begin() as db:
        await management.finish(db, work.run, success=False, **asdict(usage))
