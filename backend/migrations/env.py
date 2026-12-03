import asyncio

from alembic import context
from sqlalchemy.engine import Connection

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import create_database_engine, database_loop_factory

version_table = context.config.get_main_option("version_table", "alembic_version")


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, version_table=version_table)
    with context.begin_transaction():
        context.run_migrations()


async def run_online() -> None:
    config = context.config
    settings = config.attributes.get("settings")
    engine = create_database_engine(
        Settings.from_environment() if settings is None else settings,
    )
    try:
        async with engine.connect() as connection:
            await connection.run_sync(run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    context.configure(dialect_name="postgresql", literal_binds=True, version_table=version_table)
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(run_online(), loop_factory=database_loop_factory)
