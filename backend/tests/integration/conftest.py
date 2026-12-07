import os
import time
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from pydantic import SecretStr
from testcontainers.core.container import DockerContainer

from real_estate_ai.config import Settings
from real_estate_ai.modules.identity import markers, profile, recovery, registration

DB_IMAGE = "real-estate-ai-postgres:17.12"
TEST_DATABASE = "real_estate_test"
TEST_PASSWORD = "test-only:@%"


@pytest.fixture
def migration_config(database):
    config = Config(str(Path(__file__).resolve().parents[2] / "alembic.ini"))
    config.attributes["settings"] = database
    return config


@pytest.fixture
def identity_mail_settings(database, migration_config, tmp_path, monkeypatch):
    command.upgrade(migration_config, "head")
    queue = Config(str(Path(migration_config.config_file_name)), ini_section="queue")
    queue.attributes["settings"] = database
    command.upgrade(queue, "head")
    # Windows tests exercise the protocol around PostgreSQL. Chromium against Linux
    # Compose exercises fsync and the actual journal implementation.
    if not hasattr(os, "O_DIRECTORY"):
        monkeypatch.setattr(registration, "sync_directory", lambda path: None)
        monkeypatch.setattr(recovery, "check_marker_directory", lambda path: None)
        monkeypatch.setattr(profile, "check_marker_directory", lambda path: None)
        records = {}

        def publish(path, account, change, previous):
            if records.get(account) != change:
                assert records.get(account) == previous
                records[account] = change

        monkeypatch.setattr(markers, "publish_marker", publish)
    return database.model_copy(update={"security_marker_dir": tmp_path})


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
