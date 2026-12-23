"""Integration tests for Alembic migrations on an isolated test database."""

from __future__ import annotations

import asyncio

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.config import ConfigurationError

pytestmark = pytest.mark.integration


def _scalar(url: URL, statement: str) -> object:
    async def fetch() -> object:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                return await connection.scalar(text(statement))
        finally:
            await engine.dispose()

    return asyncio.run(fetch())


def _execute(url: URL, statement: str) -> None:
    async def run() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                await connection.execute(text(statement))
        finally:
            await engine.dispose()

    asyncio.run(run())


def _btree_gist_installed(url: URL) -> bool:
    return _scalar(url, "SELECT 1 FROM pg_extension WHERE extname = 'btree_gist'") == 1


def _head_revision(migrations_dir: str) -> str:
    config = Config()
    config.set_main_option("script_location", migrations_dir)
    head = ScriptDirectory.from_config(config).get_current_head()
    assert head is not None
    return head


def test_upgrade_from_empty_database_reaches_head(
    migrated_database_url: URL,
    migrations_dir: str,
) -> None:
    version = _scalar(migrated_database_url, "SELECT version_num FROM alembic_version")

    assert version == _head_revision(migrations_dir)


def test_btree_gist_extension_is_installed(migrated_database_url: URL) -> None:
    installed = _scalar(
        migrated_database_url,
        "SELECT 1 FROM pg_extension WHERE extname = 'btree_gist'",
    )

    assert installed == 1


def test_migrations_run_only_on_the_temporary_database(migrated_database_url: URL) -> None:
    current_database = _scalar(migrated_database_url, "SELECT current_database()")

    assert current_database == migrated_database_url.database


def test_migrations_are_reversible(
    fresh_database_url: URL,
    migrations_dir: str,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    assert _btree_gist_installed(fresh_database_url)

    downgrade_database(fresh_database_url, "base")
    assert _scalar(fresh_database_url, "SELECT count(*) FROM alembic_version") == 0
    # btree_gist is intentionally kept installed by the downgrade.
    assert _btree_gist_installed(fresh_database_url)

    upgrade_database(fresh_database_url, "head")
    assert _btree_gist_installed(fresh_database_url)
    assert _scalar(fresh_database_url, "SELECT version_num FROM alembic_version") == (
        _head_revision(migrations_dir)
    )


def test_phase_2_downgrade_to_0001_removes_tables_and_keeps_extension(
    fresh_database_url: URL,
    migrations_dir: str,
    upgrade_database,
    downgrade_database,
) -> None:
    phase2_tables = {
        "locations",
        "sources",
        "motorcycle_models",
        "motorcycle_model_images",
        "motorcycle_units",
    }
    upgrade_database(fresh_database_url, "head")
    tables = {
        _scalar(
            fresh_database_url,
            "SELECT tablename FROM pg_tables "
            f"WHERE schemaname = 'public' AND tablename = '{table}'",
        )
        for table in phase2_tables
    }
    assert tables == phase2_tables

    downgrade_database(fresh_database_url, "0001")
    assert _scalar(
        fresh_database_url,
        "SELECT version_num FROM alembic_version",
    ) == "0001"
    remaining = {
        _scalar(
            fresh_database_url,
            f"SELECT to_regclass('public.{table}')",
        )
        for table in phase2_tables
    }
    assert remaining == {None}
    assert _btree_gist_installed(fresh_database_url)

    upgrade_database(fresh_database_url, "head")
    assert _scalar(
        fresh_database_url,
        "SELECT version_num FROM alembic_version",
    ) == _head_revision(migrations_dir)
    restored = {
        _scalar(
            fresh_database_url,
            "SELECT tablename FROM pg_tables "
            f"WHERE schemaname = 'public' AND tablename = '{table}'",
        )
        for table in phase2_tables
    }
    assert restored == phase2_tables


def test_phase_3_downgrade_to_0002_removes_new_tables_and_keeps_phase_2(
    fresh_database_url: URL,
    migrations_dir: str,
    upgrade_database,
    downgrade_database,
) -> None:
    phase2_tables = {
        "locations",
        "sources",
        "motorcycle_models",
        "motorcycle_model_images",
        "motorcycle_units",
    }
    phase3_tables = {"clients", "admin_users"}
    upgrade_database(fresh_database_url, "head")
    for table in phase2_tables | phase3_tables:
        assert (
            _scalar(
                fresh_database_url,
                f"SELECT to_regclass('public.{table}')",
            )
            is not None
        )
    _execute(
        fresh_database_url,
        """
        INSERT INTO locations (id, code, name, address_line, timezone)
        VALUES (
            '00000000-0000-0000-0000-000000000001',
            'phase2_keep',
            'Phase 2 keep',
            'Address',
            'Europe/Moscow'
        )
        """,
    )

    downgrade_database(fresh_database_url, "0002")

    assert _scalar(
        fresh_database_url,
        "SELECT version_num FROM alembic_version",
    ) == "0002"
    for table in phase3_tables:
        assert (
            _scalar(
                fresh_database_url,
                f"SELECT to_regclass('public.{table}')",
            )
            is None
        )
    for table in phase2_tables:
        assert (
            _scalar(
                fresh_database_url,
                f"SELECT to_regclass('public.{table}')",
            )
            is not None
        )
    assert (
        _scalar(
            fresh_database_url,
            "SELECT count(*) FROM locations WHERE code = 'phase2_keep'",
        )
        == 1
    )
    assert _btree_gist_installed(fresh_database_url)

    upgrade_database(fresh_database_url, "head")

    assert _scalar(
        fresh_database_url,
        "SELECT version_num FROM alembic_version",
    ) == _head_revision(migrations_dir)
    for table in phase3_tables:
        assert (
            _scalar(
                fresh_database_url,
                f"SELECT to_regclass('public.{table}')",
            )
            is not None
        )
    assert (
        _scalar(
            fresh_database_url,
            "SELECT count(*) FROM locations WHERE code = 'phase2_keep'",
        )
        == 1
    )


def test_downgrade_keeps_preexisting_extension(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    # Simulate a cluster where btree_gist existed before the migration ran.
    _execute(fresh_database_url, "CREATE EXTENSION btree_gist")
    assert _btree_gist_installed(fresh_database_url)

    upgrade_database(fresh_database_url, "head")
    downgrade_database(fresh_database_url, "base")

    assert _btree_gist_installed(fresh_database_url)
    assert _scalar(fresh_database_url, "SELECT count(*) FROM alembic_version") == 0


def test_explicit_test_url_takes_priority_over_application_settings(
    fresh_database_url: URL,
    make_alembic_config,
) -> None:
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("DB_HOST", "application-db.invalid")
    monkeypatch.setenv("DB_PORT", "1")
    monkeypatch.setenv("DB_NAME", "lanzatop_application")
    monkeypatch.setenv("DB_USER", "application_user")
    monkeypatch.setenv("DB_PASSWORD", "application_password")
    try:
        command.upgrade(make_alembic_config(fresh_database_url), "head")
    finally:
        monkeypatch.undo()

    installed = _scalar(
        fresh_database_url,
        "SELECT 1 FROM pg_extension WHERE extname = 'btree_gist'",
    )
    assert installed == 1


def test_alembic_without_url_or_settings_fails_clearly(
    fresh_database_url: URL,
    migrations_dir: str,
) -> None:
    config = Config()
    config.set_main_option("script_location", migrations_dir)

    monkeypatch = pytest.MonkeyPatch()
    for name in ("DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    try:
        with pytest.raises(ConfigurationError, match="DB_NAME is required"):
            command.upgrade(config, "head")
    finally:
        monkeypatch.undo()

    assert _scalar(fresh_database_url, "SELECT to_regclass('public.alembic_version')") is None
