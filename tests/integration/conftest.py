"""Fixtures for integration tests against an isolated PostgreSQL database.

Safety model:

* ``TEST_DATABASE_URL`` must point to a database that is explicitly marked as a
  test database (``lanzatop.environment = 'test'``, set by the ``db-test``
  container init script) and whose name starts with ``lanzatop_test``.
* Every test run creates its own uniquely named database ``lanzatop_test_<hex>``
  and only ever drops that generated name. Existing databases and schemas are
  never modified, and no destructive statement is executed against the database
  from ``TEST_DATABASE_URL`` itself.
* Alembic receives the URL only through ``config.attributes`` so no
  ConfigParser interpolation is involved; ``DB_*`` variables are removed while
  migrations run, so a silent fallback to the application database is
  impossible.
"""

from __future__ import annotations

import asyncio
import os
import re
import secrets
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

PROJECT_ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = str(PROJECT_ROOT / "migrations")

TEST_DATABASE_ENV = "TEST_DATABASE_URL"
TEST_DATABASE_PREFIX = "lanzatop_test"
TEMP_DATABASE_PATTERN = re.compile(r"^lanzatop_test_[0-9a-f]{8}$")
MAINTENANCE_DATABASE = "postgres"
APPLICATION_ENV_VARIABLES = (
    "DB_HOST",
    "DB_PORT",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
)


def _test_database_url() -> URL:
    raw = os.environ.get(TEST_DATABASE_ENV, "").strip()
    if not raw:
        pytest.skip(f"{TEST_DATABASE_ENV} is not set; integration tests are skipped")

    url = make_url(raw)
    if url.drivername in {"postgresql", "postgres"}:
        url = url.set(drivername="postgresql+asyncpg")
    if url.drivername != "postgresql+asyncpg":
        pytest.exit(
            f"{TEST_DATABASE_ENV} must use the postgresql+asyncpg driver",
            returncode=1,
        )
    if not url.database:
        pytest.exit(f"{TEST_DATABASE_ENV} must include a database name", returncode=1)
    return url


async def _inspect_database(url: URL) -> tuple[str, str | None]:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            database = await connection.scalar(text("SELECT current_database()"))
            marker = await connection.scalar(
                text("SELECT current_setting('lanzatop.environment', true)")
            )
    finally:
        await engine.dispose()
    return str(database), marker


async def _create_database(maintenance_url: URL, name: str) -> None:
    if not TEMP_DATABASE_PATTERN.fullmatch(name):
        raise RuntimeError(f"Refusing to create database with unexpected name: {name!r}")
    # CREATE DATABASE cannot run inside a transaction block, hence AUTOCOMMIT.
    engine = create_async_engine(
        maintenance_url,
        isolation_level="AUTOCOMMIT",
        poolclass=NullPool,
    )
    try:
        async with engine.connect() as connection:
            await connection.execute(text(f'CREATE DATABASE "{name}"'))
    finally:
        await engine.dispose()


async def _drop_database(maintenance_url: URL, name: str) -> None:
    if not TEMP_DATABASE_PATTERN.fullmatch(name):
        raise RuntimeError(f"Refusing to drop database with unexpected name: {name!r}")
    engine = create_async_engine(
        maintenance_url,
        isolation_level="AUTOCOMMIT",
        poolclass=NullPool,
    )
    try:
        async with engine.connect() as connection:
            await connection.execute(
                text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
            )
    finally:
        await engine.dispose()


def _verified_base_url() -> URL:
    url = _test_database_url()
    database, marker = asyncio.run(_inspect_database(url))
    if not database.startswith(TEST_DATABASE_PREFIX):
        pytest.exit(
            "Refusing to run integration tests: database name does not start with "
            f"{TEST_DATABASE_PREFIX!r}",
            returncode=1,
        )
    if marker != "test":
        pytest.exit(
            "Refusing to run integration tests: database is not marked as a test "
            "database (lanzatop.environment != 'test')",
            returncode=1,
        )
    return url


def alembic_config(url: URL) -> Config:
    """Build an Alembic config whose URL is passed outside ConfigParser."""
    config = Config()
    config.set_main_option("script_location", MIGRATIONS_DIR)
    config.attributes["sqlalchemy_url"] = url
    return config


def _application_environment_free() -> pytest.MonkeyPatch:
    monkeypatch = pytest.MonkeyPatch()
    for name in APPLICATION_ENV_VARIABLES:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def run_upgrade(url: URL, revision: str) -> None:
    """Upgrade a test database with the application DB_* settings removed."""
    monkeypatch = _application_environment_free()
    try:
        command.upgrade(alembic_config(url), revision)
    finally:
        monkeypatch.undo()


def run_downgrade(url: URL, revision: str) -> None:
    """Downgrade a test database with the application DB_* settings removed."""
    monkeypatch = _application_environment_free()
    try:
        command.downgrade(alembic_config(url), revision)
    finally:
        monkeypatch.undo()


def _create_temp_database(base_url: URL) -> tuple[URL, URL, str]:
    maintenance_url = base_url.set(database=MAINTENANCE_DATABASE)
    name = f"{TEST_DATABASE_PREFIX}_{secrets.token_hex(4)}"
    asyncio.run(_create_database(maintenance_url, name))
    return base_url.set(database=name), maintenance_url, name


@pytest.fixture(scope="session")
def temp_database_url() -> Iterator[URL]:
    """A uniquely named, empty database created and dropped by this test run."""
    base_url = _verified_base_url()
    temp_url, maintenance_url, name = _create_temp_database(base_url)
    try:
        yield temp_url
    finally:
        asyncio.run(_drop_database(maintenance_url, name))


@pytest.fixture(scope="session")
def migrated_database_url(temp_database_url: URL) -> URL:
    """The temporary database upgraded to Alembic head."""
    run_upgrade(temp_database_url, "head")
    return temp_database_url


@pytest.fixture
def fresh_database_url() -> Iterator[URL]:
    """An additional empty database for tests that need an independent state."""
    base_url = _verified_base_url()
    temp_url, maintenance_url, name = _create_temp_database(base_url)
    try:
        yield temp_url
    finally:
        asyncio.run(_drop_database(maintenance_url, name))


@pytest.fixture(scope="session")
def migrations_dir() -> str:
    return MIGRATIONS_DIR


@pytest.fixture
def make_alembic_config():
    return alembic_config


@pytest.fixture
def upgrade_database():
    return run_upgrade


@pytest.fixture
def downgrade_database():
    return run_downgrade
