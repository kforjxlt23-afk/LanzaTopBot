"""Integration tests for explicit request-number sequence years (migration 0008)."""

from __future__ import annotations

import asyncio

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration


def _fetchall(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> list[tuple]:
    async def fetch() -> list[tuple]:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                result = await connection.execute(text(statement), params or {})
                return [tuple(row) for row in result]
        finally:
            await engine.dispose()

    return asyncio.run(fetch())


def _execute(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> None:
    async def run() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                await connection.execute(text(statement), params or {})
        finally:
            await engine.dispose()

    asyncio.run(run())


def _scalar(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> object:
    rows = _fetchall(url, statement, params)
    assert len(rows) == 1 and len(rows[0]) == 1
    return rows[0][0]


def _expect_integrity_error(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> IntegrityError:
    async def run() -> IntegrityError:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            try:
                async with engine.begin() as connection:
                    await connection.execute(text(statement), params or {})
            except IntegrityError as exc:
                return exc
        finally:
            await engine.dispose()
        raise AssertionError(f"Expected IntegrityError for: {statement}")

    return asyncio.run(run())


def _sqlstate(exc: IntegrityError) -> str | None:
    state = getattr(exc.orig, "sqlstate", None)
    return str(state) if state is not None else None


def test_0008_removes_year_default_and_sequence(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0011"
    assert (
        _scalar(
            url,
            """
            SELECT column_default
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'request_number_sequences'
              AND column_name = 'year'
            """,
        )
        is None
    )
    assert (
        _scalar(
            url,
            "SELECT to_regclass('public.request_number_sequences_year_seq')",
        )
        is None
    )
    assert (
        _scalar(
            url,
            "SELECT pg_get_serial_sequence("
            "'public.request_number_sequences', 'year')",
        )
        is None
    )
    assert (
        _scalar(
            url,
            """
            SELECT count(*)
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public' AND c.relkind = 'S'
            """,
        )
        == 0
    )


def test_year_insert_requires_explicit_value(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    exc = _expect_integrity_error(
        url,
        "INSERT INTO request_number_sequences (last_value) VALUES (1)",
    )
    assert _sqlstate(exc) == "23502"
    assert _scalar(url, "SELECT count(*) FROM request_number_sequences") == 0

    _execute(
        url,
        "INSERT INTO request_number_sequences (year, last_value) "
        "VALUES (2031, 1)",
    )
    assert (
        _scalar(
            url,
            "SELECT last_value FROM request_number_sequences WHERE year = 2031",
        )
        == 1
    )


def test_downgrade_0008_restores_sequence_and_reupgrade_removes_it(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    _execute(
        url,
        "INSERT INTO request_number_sequences (year, last_value) "
        "VALUES (2031, 7)",
    )

    downgrade_database(url, "0007")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0007"
    assert (
        _scalar(
            url,
            "SELECT pg_get_serial_sequence("
            "'public.request_number_sequences', 'year')",
        )
        == "public.request_number_sequences_year_seq"
    )
    default = _scalar(
        url,
        """
        SELECT column_default
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'request_number_sequences'
          AND column_name = 'year'
        """,
    )
    assert default is not None
    assert "nextval" in str(default)
    assert "request_number_sequences_year_seq" in str(default)
    assert (
        _fetchall(
            url,
            """
            SELECT seqtypid::regtype::text, seqstart, seqincrement,
                   seqmin, seqmax, seqcache, seqcycle
            FROM pg_sequence s
            JOIN pg_class c ON c.oid = s.seqrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public'
              AND c.relname = 'request_number_sequences_year_seq'
            """,
        )
        == [("smallint", 1, 1, 1, 32767, 1, False)]
    )
    assert (
        _scalar(
            url,
            "SELECT last_value FROM request_number_sequences WHERE year = 2031",
        )
        == 7
    )

    upgrade_database(url, "0008")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0008"
    assert (
        _scalar(
            url,
            "SELECT to_regclass('public.request_number_sequences_year_seq')",
        )
        is None
    )
    assert (
        _scalar(
            url,
            "SELECT pg_get_serial_sequence("
            "'public.request_number_sequences', 'year')",
        )
        is None
    )
    assert (
        _scalar(
            url,
            "SELECT last_value FROM request_number_sequences WHERE year = 2031",
        )
        == 7
    )
