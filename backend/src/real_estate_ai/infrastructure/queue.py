from typing import Any

from procrastinate import App, JobContext, PsycopgConnector
from procrastinate.tasks import Task
from sqlalchemy.ext.asyncio import AsyncSession

from real_estate_ai.config import Settings

HEARTBEAT_INTERVAL = 5
STALE_WORKER_TIMEOUT = 30

# Lock and requeue in one statement so concurrent sweeps cannot retry a newer attempt.
# Use the vendor transition to preserve its abort and queueing-lock semantics.
RECOVER_STALLED = """
WITH stalled AS MATERIALIZED (
    SELECT job.id
    FROM procrastinate_jobs AS job
    LEFT JOIN procrastinate_workers AS worker ON worker.id = job.worker_id
    WHERE job.status = 'doing'
      AND (
        job.worker_id IS NULL
        OR worker.last_heartbeat < now() - make_interval(secs => %(stale_seconds)s)
      )
    ORDER BY job.id
    LIMIT 100
    FOR UPDATE OF job SKIP LOCKED
)
SELECT id, procrastinate_retry_job_v2(id, now(), NULL, NULL, NULL)
FROM stalled
"""


async def enqueue_in_transaction(session: AsyncSession, task: Task, **kwargs: Any) -> int:
    if not session.in_transaction():
        raise RuntimeError("Job enqueue requires an active application transaction")
    connection = await session.connection()
    driver = (await connection.get_raw_connection()).driver_connection
    return await task.configure(connection=driver).defer_async(**kwargs)


async def recover_stalled_jobs(app: App) -> int:
    rows = await app.connector.execute_query_all_async(
        RECOVER_STALLED, stale_seconds=STALE_WORKER_TIMEOUT
    )
    return len(rows)


def create_queue(settings: Settings) -> App:
    connector = PsycopgConnector(
        kwargs={
            "host": settings.db_host,
            "port": settings.db_port,
            "dbname": settings.db_name,
            "user": settings.db_user,
            "password": settings.db_password.get_secret_value(),
        },
        min_size=1,
        max_size=5,
    )
    app = App(connector=connector)

    @app.periodic(cron="0 3 * * *")
    @app.task(name="queue.cleanup", queue="maintenance", pass_context=True)
    async def cleanup(context: JobContext, timestamp: int) -> None:
        await context.app.job_manager.delete_old_jobs(nb_hours=24 * 7)

    return app
