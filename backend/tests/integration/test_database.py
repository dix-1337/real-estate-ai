import asyncio
import time
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from testcontainers.core.container import DockerContainer

from real_estate_ai.config import Settings
from real_estate_ai.infrastructure.database import create_database_engine, database_loop_factory
from real_estate_ai.main import create_app

DB_IMAGE = "real-estate-ai-postgres:17.12"
TEST_DATABASE = "real_estate_test"
TEST_PASSWORD = "test-only:@%"
EXTENSIONS = text(
    "SELECT extname, extversion FROM pg_extension "
    "WHERE extname IN ('postgis', 'vector') ORDER BY extname"
)


@pytest.fixture
def database():
    container = (
        DockerContainer(DB_IMAGE)
        .with_env("POSTGRES_DB", TEST_DATABASE)
        .with_env("POSTGRES_USER", TEST_DATABASE)
        .with_env("POSTGRES_PASSWORD", TEST_PASSWORD)
        .with_tmpfs_mount("/var/lib/postgresql/data")
    )
    # Docker chooses a free host port and publishes it only on loopback.
    container.ports["5432/tcp"] = ("127.0.0.1", None)
    if not container.get_docker_client().client.images.list(name=DB_IMAGE):
        pytest.fail("Build the project image first with docker compose build postgres")

    with container:
        port = int(container.get_exposed_port(5432))
        bindings = container.get_wrapped_container().ports["5432/tcp"]
        assert bindings == [{"HostIp": "127.0.0.1", "HostPort": str(port)}]
        for _ in range(60):
            try:
                with psycopg.connect(
                    host="127.0.0.1",
                    port=port,
                    dbname=TEST_DATABASE,
                    user=TEST_DATABASE,
                    password=TEST_PASSWORD,
                    connect_timeout=1,
                ):
                    break
            except psycopg.OperationalError:
                time.sleep(0.5)
        else:
            pytest.fail("The isolated PostgreSQL container did not accept connections")
        yield Settings(
            db_port=port,
            db_name=TEST_DATABASE,
            db_user=TEST_DATABASE,
            db_password=SecretStr(TEST_PASSWORD),
        )


@pytest.fixture
def migration_config(database):
    config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    config.attributes["settings"] = database
    return config


async def check_extensions(settings, *, installed):
    engine = create_database_engine(settings)
    try:
        async with engine.connect() as connection:
            assert await connection.scalar(text("SHOW server_version_num")) == "170012"
            assert await connection.scalar(text("SELECT current_database()")) == TEST_DATABASE
            expected = [("postgis", "3.7.0"), ("vector", "0.8.7")] if installed else []
            assert (await connection.execute(EXTENSIONS)).all() == expected
            if installed:
                assert await connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                    "0001"
                )
    finally:
        await engine.dispose()


def test_clean_database_migration_and_round_trip(database, migration_config):
    with asyncio.Runner(loop_factory=database_loop_factory) as run:
        run.run(check_extensions(database, installed=False))
        command.upgrade(migration_config, "head")
        command.upgrade(migration_config, "head")
        run.run(check_extensions(database, installed=True))
        command.downgrade(migration_config, "base")
        run.run(check_extensions(database, installed=False))


def test_async_sessions_constraints_and_search(database, migration_config):
    command.upgrade(migration_config, "head")
    try:
        asyncio.run(exercise_sessions(database), loop_factory=database_loop_factory)
    finally:
        command.downgrade(migration_config, "base")


async def exercise_sessions(settings):
    app = create_app(settings)
    async with app.router.lifespan_context(app):
        sessions = app.state.db_sessions
        async with sessions.begin() as session:
            await session.execute(
                text("""
                CREATE TABLE database_probe (
                    id integer PRIMARY KEY,
                    price numeric(12,2) NOT NULL CHECK (price > 0),
                    location geography(Point, 4326) NOT NULL,
                    embedding vector(3) NOT NULL
                )
            """)
            )

        insert = text("""
            INSERT INTO database_probe (id, price, location, embedding)
            VALUES (:id, :price, ST_MakePoint(:lon, 0), :embedding)
        """)
        first = {"id": 1, "price": 99, "lon": 0, "embedding": "[1,0,0]"}
        second = {"id": 2, "price": 10, "lon": 1, "embedding": "[0,1,0]"}
        try:
            async with sessions.begin() as session:
                await session.execute(insert, [first, second])
            async with sessions() as session:
                await session.execute(insert, first | {"id": 3})
                await session.rollback()

            with pytest.raises(IntegrityError) as invalid:
                async with sessions.begin() as session:
                    await session.execute(insert, first | {"id": 4})
                    await session.execute(insert, second | {"id": 5, "price": -1})
            assert invalid.value.orig.sqlstate == "23514"

            contenders = asyncio.Barrier(2)

            async def compete():
                try:
                    async with sessions.begin() as session:
                        await session.connection()
                        await contenders.wait()
                        await session.execute(insert, second | {"id": 6})
                except IntegrityError as error:
                    return error.orig.sqlstate
                return "committed"

            async with asyncio.timeout(10):
                assert sorted(await asyncio.gather(compete(), compete())) == ["23505", "committed"]

            async with sessions() as session:
                ids = await session.scalars(text("SELECT id FROM database_probe ORDER BY id"))
                assert ids.all() == [1, 2, 6]
                nearest = await session.scalars(
                    text("""
                    SELECT id FROM database_probe
                    ORDER BY embedding <-> '[1,0,0]' LIMIT 1
                """)
                )
                assert nearest.all() == [1]
                nearby = await session.scalars(
                    text("""
                    SELECT id FROM database_probe
                    WHERE ST_DWithin(location, ST_MakePoint(0, 0), 1000)
                """)
                )
                assert nearby.all() == [1]
        finally:
            async with sessions.begin() as session:
                await session.execute(text("DROP TABLE database_probe"))
