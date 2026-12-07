import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import Any

from procrastinate import App, JobContext
from procrastinate.worker import Worker

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import database_loop_factory
from real_estate_ai.infrastructure.queue import (
    HEARTBEAT_INTERVAL,
    STALE_WORKER_TIMEOUT,
    create_queue,
    recover_stalled_jobs,
)
from real_estate_ai.modules.identity.tasks import register_identity_tasks
from real_estate_ai.modules.identity.verification_mail import (
    register_email_change_mail,
    register_email_change_notice,
    register_recovery_mail,
    register_verification_mail,
)

logger = logging.getLogger(__name__)


async def job_deadline(
    call_next: Callable[[], Awaitable[Any]], context: JobContext, worker: Worker
) -> Any:
    async with asyncio.timeout(30):
        return await call_next()


async def recover_periodically(app: App) -> None:
    while True:
        async with asyncio.timeout(10):
            recovered = await recover_stalled_jobs(app)
        if recovered:
            logger.info("Handled %d stalled jobs", recovered)
        await asyncio.sleep(10)


async def run_worker(app: App) -> None:
    async with app.open_async(), asyncio.TaskGroup() as tasks:
        recovery = tasks.create_task(recover_periodically(app))
        try:
            await app.run_worker_async(
                concurrency=2,
                update_heartbeat_interval=HEARTBEAT_INTERVAL,
                stalled_worker_timeout=STALE_WORKER_TIMEOUT,
                shutdown_graceful_timeout=35,
                worker_middleware=[job_deadline],
            )
        finally:
            recovery.cancel()


def main() -> None:
    settings = Settings.from_environment()
    logging.basicConfig(level=settings.log_level, format="%(message)s")
    app = create_queue(settings)
    register_identity_tasks(app, settings)
    register_verification_mail(app, settings)
    register_recovery_mail(app, settings)
    register_email_change_mail(app, settings)
    register_email_change_notice(app, settings)
    asyncio.run(run_worker(app), loop_factory=database_loop_factory)


if __name__ == "__main__":
    main()
