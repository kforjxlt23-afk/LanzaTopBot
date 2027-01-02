"""Integration tests for B-01 status-history TRUNCATE protection."""

from __future__ import annotations

import asyncio
import uuid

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


def _execute_many(
    url: URL,
    statements: list[tuple[str, dict[str, object]]],
) -> None:
    async def run() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                for statement, params in statements:
                    await connection.execute(text(statement), params)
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


def _seed_histories(url: URL) -> dict[str, uuid.UUID]:
    ids = {
        "location": uuid.uuid4(),
        "source": uuid.uuid4(),
        "client": uuid.uuid4(),
        "admin": uuid.uuid4(),
        "request": uuid.uuid4(),
        "booking": uuid.uuid4(),
        "request_history": uuid.uuid4(),
        "booking_history": uuid.uuid4(),
    }
    _execute_many(
        url,
        [
            (
                """
                INSERT INTO locations (id, code, name, address_line, timezone)
                VALUES (:id, 'b01_location', 'B01 location', 'Address',
                        'Europe/Moscow')
                """,
                {"id": ids["location"]},
            ),
            (
                "INSERT INTO sources (id, code, title) "
                "VALUES (:id, 'b01_source', 'B01 source')",
                {"id": ids["source"]},
            ),
            (
                "INSERT INTO clients (id, first_name) "
                "VALUES (:id, 'B01 Client')",
                {"id": ids["client"]},
            ),
            (
                """
                INSERT INTO admin_users (id, login, password_hash, role)
                VALUES (:id, 'b01_admin', 'hash', 'admin')
                """,
                {"id": ids["admin"]},
            ),
            (
                """
                INSERT INTO requests
                    (id, public_no, direction, source_id, client_id,
                     location_id, status, created_by_admin_id)
                VALUES
                    (:id, '2026-000101', 'service', :source_id, :client_id,
                     :location_id, 'new', :admin_id)
                """,
                {
                    "id": ids["request"],
                    "source_id": ids["source"],
                    "client_id": ids["client"],
                    "location_id": ids["location"],
                    "admin_id": ids["admin"],
                },
            ),
            (
                """
                INSERT INTO bookings
                    (id, request_id, paid_start, paid_end, status)
                VALUES
                    (:id, :request_id, '2026-06-01T10:00:00+00:00',
                     '2026-06-01T12:00:00+00:00', 'tentative')
                """,
                {"id": ids["booking"], "request_id": ids["request"]},
            ),
            (
                """
                INSERT INTO request_status_history
                    (id, request_id, from_status, to_status,
                     changed_by_admin_id)
                VALUES (:id, :request_id, NULL, 'new', :admin_id)
                """,
                {
                    "id": ids["request_history"],
                    "request_id": ids["request"],
                    "admin_id": ids["admin"],
                },
            ),
            (
                """
                INSERT INTO booking_status_history
                    (id, booking_id, from_status, to_status,
                     changed_by_admin_id)
                VALUES (:id, :booking_id, NULL, 'tentative', :admin_id)
                """,
                {
                    "id": ids["booking_history"],
                    "booking_id": ids["booking"],
                    "admin_id": ids["admin"],
                },
            ),
            (
                "INSERT INTO request_number_sequences (year, last_value) "
                "VALUES (2031, 1)",
                {},
            ),
        ],
    )
    return ids


def test_truncate_guard_function_and_triggers_exist(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    assert (
        _scalar(
            url,
            "SELECT to_regprocedure("
            "'public.prevent_status_history_truncate()')",
        )
        is not None
    )
    rows = _fetchall(
        url,
        """
        SELECT c.relname, t.tgname, t.tgtype, t.tgdeferrable,
               t.tginitdeferred, p.proname
        FROM pg_trigger t
        JOIN pg_class c ON c.oid = t.tgrelid
        JOIN pg_proc p ON p.oid = t.tgfoid
        WHERE NOT t.tgisinternal
          AND t.tgname IN (
              'trg_request_status_history_truncate_guard',
              'trg_booking_status_history_truncate_guard'
          )
        """,
    )
    triggers = {row[1]: row for row in rows}
    assert set(triggers) == {
        "trg_request_status_history_truncate_guard",
        "trg_booking_status_history_truncate_guard",
    }
    expected_tables = {
        "trg_request_status_history_truncate_guard": "request_status_history",
        "trg_booking_status_history_truncate_guard": "booking_status_history",
    }
    for name, row in triggers.items():
        assert row[0] == expected_tables[name]
        assert row[2] & 2
        assert not row[2] & 1
        assert row[2] & 32
        assert row[3] is False
        assert row[4] is False
        assert row[5] == "prevent_status_history_truncate"


@pytest.mark.parametrize(
    ("table", "other_table"),
    [
        ("request_status_history", "booking_status_history"),
        ("booking_status_history", "request_status_history"),
    ],
)
def test_truncate_each_protected_table_is_rejected(
    fresh_database_url: URL,
    upgrade_database,
    table: str,
    other_table: str,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    _seed_histories(url)

    exc = _expect_integrity_error(url, f"TRUNCATE {table}")
    assert _sqlstate(exc) == "23514"
    assert f"{table} cannot be truncated" in str(exc)
    assert _scalar(url, f"SELECT count(*) FROM {table}") == 1
    assert _scalar(url, f"SELECT count(*) FROM {other_table}") == 1


def test_truncate_multiple_tables_is_rejected_atomically(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    _seed_histories(url)

    exc = _expect_integrity_error(
        url,
        "TRUNCATE request_status_history, booking_status_history",
    )
    assert _sqlstate(exc) == "23514"
    assert "cannot be truncated" in str(exc)
    assert _scalar(url, "SELECT count(*) FROM request_status_history") == 1
    assert _scalar(url, "SELECT count(*) FROM booking_status_history") == 1

    exc = _expect_integrity_error(
        url,
        "TRUNCATE request_status_history, request_number_sequences",
    )
    assert _sqlstate(exc) == "23514"
    assert "request_status_history cannot be truncated" in str(exc)
    assert _scalar(url, "SELECT count(*) FROM request_status_history") == 1
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM request_number_sequences WHERE year = 2031",
        )
        == 1
    )


def test_truncate_cascade_is_rejected_and_preserves_data(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    _seed_histories(url)

    exc = _expect_integrity_error(url, "TRUNCATE bookings CASCADE")
    assert _sqlstate(exc) == "23514"
    assert "booking_status_history cannot be truncated" in str(exc)
    assert _scalar(url, "SELECT count(*) FROM bookings") == 1
    assert _scalar(url, "SELECT count(*) FROM booking_status_history") == 1


def test_truncate_restart_identity_is_rejected(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    _seed_histories(url)

    exc = _expect_integrity_error(
        url,
        "TRUNCATE TABLE request_status_history RESTART IDENTITY",
    )
    assert _sqlstate(exc) == "23514"
    assert "request_status_history cannot be truncated" in str(exc)
    assert _scalar(url, "SELECT count(*) FROM request_status_history") == 1


def test_truncate_empty_protected_table_is_rejected(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    for table in ("request_status_history", "booking_status_history"):
        assert _scalar(url, f"SELECT count(*) FROM {table}") == 0
        exc = _expect_integrity_error(url, f"TRUNCATE {table}")
        assert _sqlstate(exc) == "23514"
        assert f"{table} cannot be truncated" in str(exc)


def test_truncate_unprotected_table_remains_allowed(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    _seed_histories(url)

    _execute(url, "TRUNCATE request_number_sequences")
    assert _scalar(url, "SELECT count(*) FROM request_number_sequences") == 0
    assert _scalar(url, "SELECT count(*) FROM request_status_history") == 1


def test_insert_allowed_and_update_delete_still_blocked(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_histories(url)

    request_history_id = uuid.uuid4()
    booking_history_id = uuid.uuid4()
    _execute_many(
        url,
        [
            (
                """
                INSERT INTO request_status_history
                    (id, request_id, from_status, to_status,
                     changed_by_admin_id)
                VALUES (:id, :request_id, 'new', 'pending_confirmation',
                        :admin_id)
                """,
                {
                    "id": request_history_id,
                    "request_id": ids["request"],
                    "admin_id": ids["admin"],
                },
            ),
            (
                """
                INSERT INTO booking_status_history
                    (id, booking_id, from_status, to_status,
                     changed_by_admin_id)
                VALUES (:id, :booking_id, 'tentative', 'confirmed',
                        :admin_id)
                """,
                {
                    "id": booking_history_id,
                    "booking_id": ids["booking"],
                    "admin_id": ids["admin"],
                },
            ),
        ],
    )
    assert _scalar(url, "SELECT count(*) FROM request_status_history") == 2
    assert _scalar(url, "SELECT count(*) FROM booking_status_history") == 2

    for table, row_id in (
        ("request_status_history", request_history_id),
        ("booking_status_history", booking_history_id),
    ):
        for statement in (
            f"UPDATE {table} SET id = id WHERE id = :id",
            f"DELETE FROM {table} WHERE id = :id",
        ):
            exc = _expect_integrity_error(url, statement, {"id": row_id})
            assert _sqlstate(exc) == "23514"
            assert f"{table} is append-only" in str(exc)
        assert _scalar(url, f"SELECT count(*) FROM {table}") == 2


def test_downgrade_removes_guards_and_reupgrade_restores_them(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0009")
    url = fresh_database_url
    _seed_histories(url)

    downgrade_database(url, "0008")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0008"
    assert (
        _scalar(
            url,
            "SELECT to_regprocedure("
            "'public.prevent_status_history_truncate()')",
        )
        is None
    )
    assert (
        _scalar(
            url,
            """
            SELECT count(*)
            FROM pg_trigger
            WHERE NOT tgisinternal
              AND tgname IN (
                  'trg_request_status_history_truncate_guard',
                  'trg_booking_status_history_truncate_guard'
              )
            """,
        )
        == 0
    )
    assert _scalar(url, "SELECT count(*) FROM booking_status_history") == 1
    _execute(url, "TRUNCATE booking_status_history")
    assert _scalar(url, "SELECT count(*) FROM booking_status_history") == 0

    upgrade_database(url, "0009")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0009"
    exc = _expect_integrity_error(url, "TRUNCATE request_status_history")
    assert _sqlstate(exc) == "23514"
    assert _scalar(url, "SELECT count(*) FROM request_status_history") == 1
