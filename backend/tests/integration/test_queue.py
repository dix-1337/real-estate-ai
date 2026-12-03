import asyncio
import multiprocessing
from collections.abc import Awaitable, Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from multiprocessing.process import BaseProcess
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from procrastinate import App, JobContext, RetryStrategy
from procrastinate.jobs import Job, Status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import create_database_engine, database_loop_factory
from real_estate_ai.infrastructure.queue import (
    WorkerHeartbeatExpired,
    create_queue,
    enqueue_in_transaction,
    recover_stalled_jobs,
)
from real_estate_ai.worker import run_worker

COMMIT_EFFECT = text("INSERT INTO queue_effect VALUES (:key) ON CONFLICT DO NOTHING")


def register_probe(app: App, engine: AsyncEngine):
    @app.task(
        name="integration.probe",
        pass_context=True,
        retry=RetryStrategy(
            max_attempts=1, retry_exceptions=(RuntimeError, WorkerHeartbeatExpired)
        ),
    )
    async def probe(context: JobContext, key: str, mode: str = "normal") -> None:
        if mode == "timeout":
            await asyncio.sleep(90)
        async with engine.begin() as conn:
            await conn.execute(COMMIT_EFFECT, {"key": key})
        if context.job.attempts == 0:
            if mode == "crash":
                await asyncio.sleep(90)
            if mode == "retry":
                raise RuntimeError("Synthetic failure after commit")

    return probe


def worker_process(settings: Settings) -> None:
    async def run() -> None:
        engine = create_database_engine(settings)
        try:
            app = create_queue(settings)
            register_probe(app, engine)
            await run_worker(app)
        finally:
            await engine.dispose()

    asyncio.run(run(), loop_factory=database_loop_factory)


@contextmanager
def worker(settings: Settings) -> Iterator[BaseProcess]:
    proc = multiprocessing.get_context("spawn").Process(target=worker_process, args=(settings,))
    proc.start()
    try:
        yield proc
    finally:
        if proc.is_alive():
            proc.kill()
        proc.join(5)
        assert not proc.is_alive()
        proc.close()


async def wait_for(check: Callable[[], Awaitable], expected, timeout: int = 12) -> None:
    async with asyncio.timeout(timeout):
        while await check() != expected:
            await asyncio.sleep(0.1)


@pytest.fixture
def migrated_queue(database: Settings) -> Settings:
    config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"), ini_section="queue")
    config.attributes["settings"] = database
    command.upgrade(config, "head")
    command.upgrade(config, "head")
    return database


def test_durable_queue(migrated_queue: Settings) -> None:
    asyncio.run(exercise_queue(migrated_queue), loop_factory=database_loop_factory)


async def claim(app: App) -> Job:
    worker_id = await app.job_manager.register_worker()
    # Retry scheduling uses the Python clock, while PostgreSQL decides eligibility.
    async with asyncio.timeout(5):
        while True:
            job = await app.job_manager.fetch_job(queues=["recovery_test"], worker_id=worker_id)
            if job is not None:
                return job
            await asyncio.sleep(0.05)


async def expire_heartbeat(app: App, job: Job) -> None:
    await app.connector.execute_query_async(
        "UPDATE procrastinate_workers SET last_heartbeat=now() - interval '1 minute' "
        "WHERE id=%(worker_id)s",
        worker_id=job.worker_id,
    )


@pytest.mark.parametrize("operation", ["finish", "retry"])
def test_stale_worker_cannot_update_new_attempt(migrated_queue: Settings, operation: str) -> None:
    async def verify() -> None:
        app = create_queue(migrated_queue)

        @app.task(name="integration.fence", queue="recovery_test", retry=1)
        async def probe() -> None:
            pass

        async with app.open_async():
            job_id = await probe.defer_async()
            old = await claim(app)
            await expire_heartbeat(app, old)
            assert await recover_stalled_jobs(app) == 1
            new = await claim(app)
            assert new.id == job_id and new.attempts == 1
            assert new.worker_id != old.worker_id

            if operation == "finish":
                await app.job_manager.finish_job(old, Status.SUCCEEDED, delete_job=False)
            else:
                await app.job_manager.retry_job(old)
            [current] = await app.job_manager.list_jobs_async(id=job_id)
            assert (current.status, current.attempts, current.worker_id) == (
                "doing",
                new.attempts,
                new.worker_id,
            )
            await app.job_manager.finish_job(new, Status.SUCCEEDED, delete_job=False)
            assert await app.job_manager.get_job_status_async(job_id) == Status.SUCCEEDED

    asyncio.run(verify(), loop_factory=database_loop_factory)


@pytest.mark.parametrize("exhausted", [False, True])
def test_recovery_respects_retry_strategy(migrated_queue: Settings, exhausted: bool) -> None:
    async def verify() -> None:
        app = create_queue(migrated_queue)

        @app.task(
            name="integration.backoff",
            queue="recovery_test",
            retry=RetryStrategy(max_attempts=1, wait=60),
        )
        async def probe() -> None:
            pass

        async with app.open_async():
            job_id = await probe.defer_async()
            job = await claim(app)
            if exhausted:
                await app.job_manager.retry_job(job)
                job = await claim(app)
                assert job.attempts == 1
            await expire_heartbeat(app, job)
            before_recovery = datetime.now(UTC)
            sweeps = await asyncio.gather(recover_stalled_jobs(app), recover_stalled_jobs(app))
            assert sorted(sweeps) == [0, 1]
            [recovered] = await app.job_manager.list_jobs_async(id=job_id)
            if exhausted:
                assert (recovered.status, recovered.attempts) == ("failed", 2)
            else:
                assert (recovered.status, recovered.attempts) == ("todo", 1)
                assert recovered.scheduled_at is not None
                assert recovered.scheduled_at >= before_recovery + timedelta(seconds=60)
                worker_id = await app.job_manager.register_worker()
                assert await app.job_manager.fetch_job(["recovery_test"], worker_id) is None

    asyncio.run(verify(), loop_factory=database_loop_factory)


async def exercise_queue(settings: Settings) -> None:
    engine = create_database_engine(settings)
    sessions = async_sessionmaker(engine)
    app = create_queue(settings)
    probe = register_probe(app, engine)

    async def query(statement, **params):
        async with engine.begin() as conn:
            return await conn.execute(text(statement), params)

    async def status(job_id):
        return (
            await query(
                "SELECT status::text, attempts FROM procrastinate_jobs WHERE id=:id", id=job_id
            )
        ).one_or_none()

    async def effects():
        return (await query("SELECT key FROM queue_effect ORDER BY key")).scalars().all()

    async def enqueue(session, key, mode="normal"):
        await session.execute(text("INSERT INTO queue_source VALUES (:key)"), {"key": key})
        return await enqueue_in_transaction(session, probe, key=key, mode=mode)

    try:
        await query("CREATE TABLE queue_source(key text PRIMARY KEY)")
        await query("CREATE TABLE queue_effect(key text PRIMARY KEY REFERENCES queue_source)")
        async with sessions() as session:
            with pytest.raises(RuntimeError, match="active application transaction"):
                await enqueue_in_transaction(session, probe, key="outside")
        with worker(settings) as first_worker:
            async with sessions() as session:
                rolled_back = await enqueue(session, "rollback")
                assert await status(rolled_back) is None
                await session.rollback()
            async with sessions.begin() as session:
                committed = await enqueue(session, "commit")
                assert await status(committed) is None
            await wait_for(lambda: status(committed), ("succeeded", 1))
            assert await status(rolled_back) is None
            assert await effects() == ["commit"]

            async with sessions.begin() as session:
                crashed = await enqueue(session, "crash", "crash")
            await wait_for(effects, ["commit", "crash"])
            assert await status(crashed) == ("doing", 0)
            async with app.open_async():
                assert await recover_stalled_jobs(app) == 0
            assert await status(crashed) == ("doing", 0)
            first_worker.kill()
            first_worker.join(5)
            assert first_worker.exitcode not in (0, None)

        assert await status(crashed) == ("doing", 0)
        async with sessions.begin() as session:
            retried = await enqueue(session, "retry", "retry")
            timed_out = await enqueue(session, "timeout", "timeout")
        with worker(settings), worker(settings):
            await wait_for(lambda: status(retried), ("succeeded", 2))
            await wait_for(lambda: status(crashed), ("succeeded", 2), timeout=55)
            await wait_for(lambda: status(timed_out), ("failed", 1))
            assert await effects() == ["commit", "crash", "retry"]

            await query(
                "UPDATE procrastinate_events SET at = now() - interval '8 days' "
                "WHERE job_id IN (:committed, :timed_out)",
                committed=committed,
                timed_out=timed_out,
            )
            async with app.open_async():
                cleanup = await app.configure_task("queue.cleanup").defer_async(timestamp=0)
            await wait_for(lambda: status(cleanup), ("succeeded", 1))
            assert await status(committed) is None
            assert await status(timed_out) == ("failed", 1)
            assert await status(crashed) == ("succeeded", 2)
    finally:
        await engine.dispose()
