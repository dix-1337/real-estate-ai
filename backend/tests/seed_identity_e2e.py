"""Seed synthetic clients in the dedicated real_estate_e2e Compose database."""

import asyncio
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import create_database_engine, database_loop_factory
from real_estate_ai.modules.identity.repositories import execute
from real_estate_ai.modules.identity.security import HASHER


async def seed() -> None:
    settings = Settings.from_environment()
    if settings.db_name != "real_estate_e2e":
        raise SystemExit("Identity seed requires the dedicated E2E database")
    engine = create_database_engine(settings)
    try:
        password = HASHER.hash("synthetic rooftop snowcap")
        sessions = async_sessionmaker(engine)
        async with sessions.begin() as db:
            for index in (1, 2):
                await execute(
                    db,
                    """
                    INSERT INTO accounts (id, email, password_hash, role, status, email_verified_at)
                    VALUES (:id, :email, :password, 'client', 'active', clock_timestamp())
                    ON CONFLICT (id) DO NOTHING
                    """,
                    id=UUID(int=index),
                    email=f"identity-e2e-{index}@example.com",
                    password=password,
                )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed(), loop_factory=database_loop_factory)
