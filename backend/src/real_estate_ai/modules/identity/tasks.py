from datetime import timedelta

from procrastinate import App, RetryStrategy
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import create_database_engine
from real_estate_ai.infrastructure.queue import WorkerHeartbeatExpired

from .repositories import server_time
from .services import CLIENT_IDLE, GUEST_IDLE, STAFF_IDLE

BATCH_SIZE = 500
MAX_BATCHES = 20

CLEANUP = (
    """
    DELETE FROM accounts WHERE id IN (
        SELECT id FROM accounts
        WHERE status IN ('pending', 'blocked') AND email_verified_at IS NULL
            AND pending_expires_at <= :now
        ORDER BY pending_expires_at LIMIT :batch FOR UPDATE SKIP LOCKED
    )
    """,
    """
    DELETE FROM account_tokens WHERE id IN (
        SELECT t.id FROM accounts AS a JOIN account_tokens AS t ON t.account_id = a.id
        WHERE t.operation_expires_at <= :now AND a.pending_reset_token_id IS DISTINCT FROM t.id
            AND a.pending_email_token_id IS DISTINCT FROM t.id
        ORDER BY t.operation_expires_at LIMIT :batch FOR UPDATE OF a SKIP LOCKED
    )
    """,
    """
    DELETE FROM email_change_notices WHERE id IN (
        SELECT id FROM email_change_notices WHERE expires_at <= :now
        ORDER BY expires_at LIMIT :batch FOR UPDATE SKIP LOCKED
    )
    """,
    """
    DELETE FROM auth_sessions WHERE id IN (
        SELECT s.id FROM auth_sessions AS s JOIN accounts AS a ON a.id = s.account_id
        WHERE s.expires_at <= :now OR s.revoked_at IS NOT NULL OR
            s.last_seen_at <= CASE WHEN a.role = 'client' THEN :client_idle ELSE :staff_idle END
        ORDER BY s.expires_at LIMIT :batch FOR UPDATE OF s SKIP LOCKED
    )
    """,
    """
    DELETE FROM guest_sessions WHERE id IN (
        SELECT id FROM guest_sessions
        WHERE expires_at <= :now OR revoked_at IS NOT NULL OR last_seen_at <= :guest_idle
        ORDER BY expires_at LIMIT :batch FOR UPDATE SKIP LOCKED
    )
    """,
    """
    DELETE FROM rate_limits WHERE (scope, subject_key, window_start) IN (
        SELECT scope, subject_key, window_start FROM rate_limits WHERE window_end <= :now
        ORDER BY window_end LIMIT :batch FOR UPDATE SKIP LOCKED
    )
    """,
    """
    DELETE FROM security_audit WHERE id IN (
        SELECT id FROM security_audit WHERE occurred_at <= :audit_before
        ORDER BY occurred_at LIMIT :batch FOR UPDATE SKIP LOCKED
    )
    """,
)


async def cleanup_expired(sessions: async_sessionmaker[AsyncSession]) -> None:
    for statement in CLEANUP:
        for _ in range(MAX_BATCHES):
            async with sessions.begin() as db:
                now = await server_time(db)
                deleted = await db.execute(
                    text(statement),
                    {
                        "batch": BATCH_SIZE,
                        "now": now,
                        "client_idle": now - CLIENT_IDLE,
                        "staff_idle": now - STAFF_IDLE,
                        "guest_idle": now - GUEST_IDLE,
                        "audit_before": now - timedelta(days=90),
                    },
                )
            if deleted.rowcount < BATCH_SIZE:
                break


def register_identity_tasks(app: App, settings: Settings) -> None:
    @app.periodic(cron="17 * * * *")
    @app.task(
        name="identity.cleanup",
        queue="maintenance",
        retry=RetryStrategy(max_attempts=1, retry_exceptions=(WorkerHeartbeatExpired,)),
    )
    async def cleanup(timestamp: int) -> None:
        engine = create_database_engine(settings)
        try:
            await cleanup_expired(async_sessionmaker(engine))
        finally:
            await engine.dispose()
