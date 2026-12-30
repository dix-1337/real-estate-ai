"""PostgreSQL operation reservations. Charges survive removal of conversation content."""

from dataclasses import dataclass
from datetime import datetime
from http import HTTPStatus
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from real_estate_ai.config import Settings
from real_estate_ai.modules.identity.public import Actor
from real_estate_ai.problems import ApplicationError

# Admit a new request while at least one token remains in the rolling budget.
RESERVATION = 1
# Keep the conservative charge only when final usage cannot be established.
UNCERTAIN_CHARGE = 32_768
BUDGET_LOCK = 32_181_013
LIMITS = {None: 8, "client": 40, "agent": 20, "admin": 20}


@dataclass(frozen=True)
class Reservation:
    id: UUID
    created: bool


async def expire_stale(db: AsyncSession) -> None:
    """Settle interrupted requests even when the next admission will be denied."""
    await db.execute(
        text("""
        UPDATE ai_usage SET status='failed', finished_at=clock_timestamp(),
            charged_tokens=CASE WHEN mode='real' THEN greatest(charged_tokens, :fallback)
                                ELSE charged_tokens END
        WHERE status='running' AND created_at < clock_timestamp() - interval '90 seconds'
    """),
        {"fallback": UNCERTAIN_CHARGE},
    )


async def reserve(
    db: AsyncSession, settings: Settings, actor: Actor, request_id: UUID
) -> Reservation:
    await db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": BUDGET_LOCK})
    params = {"subject": actor.id, "request": request_id}
    prior = (
        (
            await db.execute(
                text("""
        SELECT id, status FROM ai_usage WHERE subject=:subject AND request_id=:request
    """),
                params,
            )
        )
        .mappings()
        .one_or_none()
    )
    if prior:
        if prior.status == "running":
            raise ApplicationError(HTTPStatus.CONFLICT, "AI_BUSY")
        if prior.status == "failed":
            raise ApplicationError(HTTPStatus.CONFLICT, "AI_REQUEST_FAILED")
        return Reservation(prior.id, False)
    real = settings.ai_mode == "real"
    if settings.ai_mode == "off" or (real and not settings.real_ai_configured):
        raise ApplicationError(HTTPStatus.SERVICE_UNAVAILABLE, "AI_UNAVAILABLE")
    window = (
        (
            await db.execute(
                text("""
        SELECT count(*) FILTER (WHERE subject=:subject) AS turns,
            coalesce(sum(charged_tokens) FILTER (WHERE mode='real'), 0) AS tokens,
            bool_or(subject=:subject AND status='running') AS busy
        FROM ai_usage WHERE created_at > clock_timestamp() - interval '24 hours'
    """),
                params,
            )
        )
        .mappings()
        .one()
    )
    if window.busy:
        raise ApplicationError(HTTPStatus.CONFLICT, "AI_BUSY")
    if window.turns >= LIMITS[actor.role] or (
        real and window.tokens + RESERVATION > settings.ai_daily_tokens
    ):
        raise ApplicationError(HTTPStatus.TOO_MANY_REQUESTS, "AI_QUOTA_EXCEEDED")
    reservation = uuid4()
    await db.execute(
        text("""
        INSERT INTO ai_usage (id, subject, request_id, mode, model, status, charged_tokens)
        VALUES (:id, :subject, :request, :mode, :model, 'running', :tokens)
    """),
        params
        | {
            "id": reservation,
            "mode": settings.ai_mode,
            "model": settings.llm_model if real else "demo",
            "tokens": RESERVATION if real else 0,
        },
    )
    return Reservation(reservation, True)


async def finish(
    db: AsyncSession,
    run: UUID,
    *,
    success: bool,
    calls: int,
    input_tokens: int,
    output_tokens: int,
    missing: bool,
) -> None:
    # Failed or interrupted requests may already have incurred costs.
    updated = await db.scalar(
        text("""
        UPDATE ai_usage SET status=:status, finished_at=clock_timestamp(),
            calls=:calls, input_tokens=:input, output_tokens=:output,
            charged_tokens=CASE WHEN mode='demo' THEN 0
                WHEN :uncertain THEN greatest(:fallback, :total)
                ELSE :total END
        WHERE id=:id AND status='running' RETURNING id
    """),
        {
            "id": run,
            "status": "completed" if success else "failed",
            "calls": calls,
            "input": input_tokens,
            "output": output_tokens,
            "total": input_tokens + output_tokens,
            "uncertain": missing or not success,
            "fallback": UNCERTAIN_CHARGE,
        },
    )
    if updated is None and success:
        raise ApplicationError(HTTPStatus.CONFLICT, "AI_REQUEST_FAILED")


async def statuses(db: AsyncSession, ids: list[UUID]) -> dict[UUID, tuple[str, str, datetime]]:
    if not ids:
        return {}
    rows = (
        await db.execute(
            text("""
        SELECT id, CASE WHEN status='running'
                  AND created_at < clock_timestamp() - interval '90 seconds'
                  THEN 'failed' ELSE status END AS status, mode, created_at
        FROM ai_usage WHERE id=ANY(:ids)
    """),
            {"ids": ids},
        )
    ).mappings()
    return {row.id: (row.status, row.mode, row.created_at) for row in rows}
