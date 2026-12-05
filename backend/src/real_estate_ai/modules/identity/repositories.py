from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import RowMapping, text
from sqlalchemy.ext.asyncio import AsyncSession


async def one(db: AsyncSession, query: str, **values: object) -> RowMapping | None:
    return (await db.execute(text(query), values)).mappings().one_or_none()


async def execute(db: AsyncSession, query: str, **values: object) -> None:
    await db.execute(text(query), values)


async def server_time(db: AsyncSession) -> datetime:
    return (await db.execute(text("SELECT clock_timestamp()"))).scalar_one()


async def audit(
    db: AsyncSession, action: str, outcome: str, account_id: UUID | None, trace_id: str | None
) -> None:
    await execute(
        db,
        """
        INSERT INTO security_audit (id, actor_kind, actor_account_id, action, outcome, trace_id)
        VALUES (:id, :kind, :account_id, :action, :outcome, :trace_id)
        """,
        id=uuid4(),
        kind="account" if account_id else "guest",
        account_id=account_id,
        action=action,
        outcome=outcome,
        trace_id=trace_id,
    )
