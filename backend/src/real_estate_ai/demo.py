"""Explicit demo import into an isolated local stack. No passwords or accounts."""

import asyncio
from contextlib import closing

from sqlalchemy.ext.asyncio import async_sessionmaker

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import create_database_engine, database_loop_factory
from real_estate_ai.infrastructure.storage import S3Storage
from real_estate_ai.modules.knowledge_base.seed import seed_knowledge
from real_estate_ai.modules.properties.demo import seed_properties


async def main() -> None:
    settings = Settings.from_environment()
    local = {"postgres", "127.0.0.1", "localhost"}
    if (
        settings.db_name not in {"real_estate_dev", "real_estate_e2e", "real_estate_prototype"}
        or settings.db_host not in local
        or settings.s3_endpoint.host not in {"object-storage", "127.0.0.1", "localhost"}
    ):
        raise SystemExit("Demo import requires local development or isolated E2E services")
    engine = create_database_engine(settings)
    try:
        sessions = async_sessionmaker(engine)
        with closing(S3Storage(settings)) as storage:
            added = await seed_properties(sessions, storage)
            print(
                f"Added {added} synthetic listings. Synced demo photos. Operator edits preserved."
            )
        added = await seed_knowledge(sessions)
        print(f"Added {added} published knowledge articles with local embeddings.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main(), loop_factory=database_loop_factory)
