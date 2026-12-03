import logging
from datetime import UTC, datetime
from typing import Any, Literal

from procrastinate import App, JobContext, PsycopgConnector, RetryStrategy, sql
from procrastinate.jobs import Job, Status
from procrastinate.manager import JobManager
from procrastinate.tasks import Task
from psycopg.rows import dict_row
from sqlalchemy.ext.asyncio import AsyncSession

from real_estate_ai.config import Settings

HEARTBEAT_INTERVAL = 5
STALE_WORKER_TIMEOUT = 30
logger = logging.getLogger(__name__)

LOCK_STALLED_ATTEMPTS = """
SELECT job.*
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
"""

LOCK_OWNED_ATTEMPT = """
SELECT id FROM procrastinate_jobs
WHERE id = %s AND status = 'doing' AND worker_id = %s AND attempts = %s
FOR UPDATE
"""


class WorkerHeartbeatExpired(Exception):
    """Failure passed to a task's retry strategy when its worker is lost."""


class FencedJobManager(JobManager):
    connector: PsycopgConnector

    async def finish_job(self, job: Job, status: Status, delete_job: bool) -> None:
        await self._persist_owned_attempt(
            job, "finish_job", status=status.value, delete_job=delete_job
        )

    async def retry_job(
        self,
        job: Job,
        retry_at: datetime | None = None,
        priority: int | None = None,
        queue: str | None = None,
        lock: str | None = None,
    ) -> None:
        await self._persist_owned_attempt(
            job,
            "retry_job",
            retry_at=retry_at or datetime.now(UTC),
            new_priority=priority,
            new_queue_name=queue,
            new_lock=lock,
        )

    async def _persist_owned_attempt(
        self, job: Job, operation: Literal["finish_job", "retry_job"], **params: Any
    ) -> None:
        # The vendor transition checks the job ID but has no attempt ownership check.
        async with self.connector.pool.connection() as conn, conn.transaction():
            row = await conn.execute(LOCK_OWNED_ATTEMPT, (job.id, job.worker_id, job.attempts))
            if await row.fetchone() is None:
                logger.info(
                    "Ignored stale %s for job %s, attempt %s", operation, job.id, job.attempts
                )
                return
            await conn.execute(sql.queries[operation], {"job_id": job.id, **params})


async def enqueue_in_transaction(session: AsyncSession, task: Task, **kwargs: Any) -> int:
    if not session.in_transaction():
        raise RuntimeError("Job enqueue requires an active application transaction")
    connection = await session.connection()
    driver = (await connection.get_raw_connection()).driver_connection
    return await task.configure(connection=driver).defer_async(**kwargs)


async def recover_stalled_jobs(app: App) -> int:
    app.perform_import_paths()
    async with (
        app.connector.pool.connection() as conn,
        conn.transaction(),
        conn.cursor(row_factory=dict_row) as cursor,
    ):
        await cursor.execute(LOCK_STALLED_ATTEMPTS, {"stale_seconds": STALE_WORKER_TIMEOUT})
        stalled = await cursor.fetchall()
        for row in stalled:
            job = Job.from_row(row)
            task = app.tasks.get(job.task_name)
            retry = (
                task.get_retry_exception(WorkerHeartbeatExpired(), job)
                if task and not job.abort_requested
                else None
            )
            if retry is None:
                await cursor.execute(
                    sql.queries["finish_job"],
                    {"job_id": job.id, "status": Status.FAILED.value, "delete_job": False},
                )
                continue
            decision = retry.retry_decision
            await cursor.execute(
                sql.queries["retry_job"],
                {
                    "job_id": job.id,
                    "retry_at": decision.retry_at or datetime.now(UTC),
                    "new_priority": decision.priority,
                    "new_queue_name": decision.queue,
                    "new_lock": decision.lock,
                },
            )
        return len(stalled)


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
    app.job_manager = FencedJobManager(connector)

    @app.periodic(cron="0 3 * * *")
    @app.task(
        name="queue.cleanup",
        queue="maintenance",
        pass_context=True,
        retry=RetryStrategy(max_attempts=1, retry_exceptions=(WorkerHeartbeatExpired,)),
    )
    async def cleanup(context: JobContext, timestamp: int) -> None:
        await context.app.job_manager.delete_old_jobs(nb_hours=24 * 7)

    return app
