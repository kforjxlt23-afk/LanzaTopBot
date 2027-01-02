"""Integration tests for C-01 Phase 5 cross-table link consistency."""

from __future__ import annotations

import asyncio
from itertools import count
import uuid

import pytest
from alembic.util import CommandError
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

_REQUEST_COUNTER = count(1)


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


def _exception_chain_text(exc: BaseException) -> str:
    parts: list[str] = []
    seen: set[int] = set()
    stack: list[BaseException] = [exc]
    while stack:
        current = stack.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        parts.append(str(current))
        for attribute in ("orig", "__cause__", "__context__"):
            nested = getattr(current, attribute, None)
            if isinstance(nested, BaseException):
                stack.append(nested)
    return "\n".join(parts)


def _next_public_no() -> str:
    return f"2026-{next(_REQUEST_COUNTER):06d}"


def _seed_base(url: URL) -> dict[str, uuid.UUID]:
    ids = {
        "location": uuid.uuid4(),
        "source": uuid.uuid4(),
        "client": uuid.uuid4(),
        "admin": uuid.uuid4(),
        "model": uuid.uuid4(),
    }
    _execute_many(
        url,
        [
            (
                """
                INSERT INTO locations (id, code, name, address_line, timezone)
                VALUES (:id, 'c01_location', 'C01 location', 'Address',
                        'Europe/Moscow')
                """,
                {"id": ids["location"]},
            ),
            (
                "INSERT INTO sources (id, code, title) "
                "VALUES (:id, 'c01_source', 'C01 source')",
                {"id": ids["source"]},
            ),
            (
                "INSERT INTO clients (id, first_name) "
                "VALUES (:id, 'C01 Client')",
                {"id": ids["client"]},
            ),
            (
                """
                INSERT INTO admin_users (id, login, password_hash, role)
                VALUES (:id, 'c01_admin', 'hash', 'admin')
                """,
                {"id": ids["admin"]},
            ),
            (
                """
                INSERT INTO motorcycle_models
                    (id, model_key, title, hourly_price)
                VALUES (:id, 'c01_model', 'C01 Model', 1000.00)
                """,
                {"id": ids["model"]},
            ),
        ],
    )
    return ids


def _insert_unit(url: URL, ids: dict[str, uuid.UUID]) -> uuid.UUID:
    unit_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO motorcycle_units (id, model_id, unit_code)
        VALUES (:id, :model_id, :unit_code)
        """,
        {
            "id": unit_id,
            "model_id": ids["model"],
            "unit_code": f"C01-UNIT-{unit_id.hex[:12]}",
        },
    )
    return unit_id


def _insert_request(
    url: URL,
    ids: dict[str, uuid.UUID],
    *,
    direction: str = "service",
) -> uuid.UUID:
    request_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO requests
            (id, public_no, direction, source_id, client_id, location_id,
             status, created_by_admin_id)
        VALUES
            (:id, :public_no, :direction, :source_id, :client_id,
             :location_id, 'new', :admin_id)
        """,
        {
            "id": request_id,
            "public_no": _next_public_no(),
            "direction": direction,
            "source_id": ids["source"],
            "client_id": ids["client"],
            "location_id": ids["location"],
            "admin_id": ids["admin"],
        },
    )
    return request_id


def _insert_booking(
    url: URL,
    request_id: uuid.UUID,
    *,
    status: str = "tentative",
) -> uuid.UUID:
    booking_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO bookings
            (id, request_id, paid_start, paid_end, status)
        VALUES
            (:id, :request_id, '2026-06-01T10:00:00+00:00',
             '2026-06-01T12:00:00+00:00', :status)
        """,
        {"id": booking_id, "request_id": request_id, "status": status},
    )
    return booking_id


def _insert_entry(
    url: URL,
    *,
    location_id: uuid.UUID,
    entry_type: str,
    request_id: uuid.UUID | None = None,
    booking_id: uuid.UUID | None = None,
) -> uuid.UUID:
    entry_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO calendar_entries
            (id, entry_type, request_id, booking_id, location_id, status)
        VALUES
            (:id, :entry_type, CAST(:request_id AS uuid),
             CAST(:booking_id AS uuid), :location_id, 'tentative')
        """,
        {
            "id": entry_id,
            "entry_type": entry_type,
            "request_id": request_id,
            "booking_id": booking_id,
            "location_id": location_id,
        },
    )
    return entry_id


def _insert_reservation(
    url: URL,
    *,
    unit_id: uuid.UUID,
    source_type: str,
    booking_id: uuid.UUID | None = None,
    calendar_entry_id: uuid.UUID | None = None,
    released_at: str | None = None,
) -> uuid.UUID:
    reservation_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, booking_id,
             calendar_entry_id, released_at)
        VALUES
            (:id, :unit_id,
             '[2026-06-01T10:00:00+00:00,2026-06-01T12:00:00+00:00)',
             :source_type, CAST(:booking_id AS uuid),
             CAST(:calendar_entry_id AS uuid),
             CAST(CAST(:released_at AS text) AS timestamptz))
        """,
        {
            "id": reservation_id,
            "unit_id": unit_id,
            "source_type": source_type,
            "booking_id": booking_id,
            "calendar_entry_id": calendar_entry_id,
            "released_at": released_at,
        },
    )
    return reservation_id


def test_c01_functions_and_triggers_exist_after_clean_upgrade(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0008")
    upgrade_database(fresh_database_url, "0009")
    upgrade_database(fresh_database_url, "0010")
    url = fresh_database_url

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0010"
    function_names = {
        "enforce_calendar_entry_cross_links",
        "enforce_booking_calendar_links",
        "enforce_reservation_source_links",
    }
    functions = {
        row[0]
        for row in _fetchall(
            url,
            """
            SELECT p.proname
            FROM pg_proc p
            JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE n.nspname = 'public'
            """,
        )
    }
    assert function_names <= functions

    expected_triggers = {
        ("calendar_entries", "trg_calendar_entries_cross_links"): (
            "enforce_calendar_entry_cross_links"
        ),
        ("bookings", "trg_bookings_calendar_links"): (
            "enforce_booking_calendar_links"
        ),
        (
            "motorcycle_reservations",
            "trg_motorcycle_reservations_source_links",
        ): "enforce_reservation_source_links",
    }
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
              'trg_calendar_entries_cross_links',
              'trg_bookings_calendar_links',
              'trg_motorcycle_reservations_source_links'
          )
        """,
    )
    triggers = {(row[0], row[1]): row for row in rows}
    assert set(triggers) == set(expected_triggers)
    for key, row in triggers.items():
        assert row[2] & 1
        assert not row[2] & 2
        assert row[3] is False
        assert row[4] is False
        assert row[5] == expected_triggers[key]


def test_valid_cross_table_links_and_other_source_types_are_allowed(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_base(url)
    request_one = _insert_request(url, ids)
    request_two = _insert_request(url, ids, direction="service")
    booking = _insert_booking(url, request_one)

    enduro_entry = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="enduro_booking",
        request_id=request_one,
        booking_id=booking,
    )
    _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="service_visit",
        request_id=request_two,
    )
    _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_note",
    )
    manual_unit_entry = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_unit_block",
    )

    _insert_reservation(
        url,
        unit_id=_insert_unit(url, ids),
        source_type="enduro_booking",
        booking_id=booking,
    )
    _insert_reservation(
        url,
        unit_id=_insert_unit(url, ids),
        source_type="manual_block",
        calendar_entry_id=manual_unit_entry,
    )

    assert enduro_entry is not None
    assert _scalar(url, "SELECT count(*) FROM calendar_entries") == 4
    assert _scalar(url, "SELECT count(*) FROM motorcycle_reservations") == 2


def test_calendar_entry_booking_link_is_enforced(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_base(url)
    request_one = _insert_request(url, ids)
    request_two = _insert_request(url, ids)
    request_three = _insert_request(url, ids)
    booking_one = _insert_booking(url, request_one)
    booking_two = _insert_booking(url, request_two)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO calendar_entries
            (id, entry_type, request_id, booking_id, location_id, status)
        VALUES
            (:id, 'enduro_booking', :request_id, :booking_id, :location_id,
             'tentative')
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_one,
            "booking_id": booking_two,
            "location_id": ids["location"],
        },
    )
    assert _sqlstate(exc) == "23514"
    assert "calendar_entries.enduro_booking" in str(exc)
    assert _scalar(url, "SELECT count(*) FROM calendar_entries") == 0

    entry_id = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="enduro_booking",
        request_id=request_one,
        booking_id=booking_one,
    )

    exc = _expect_integrity_error(
        url,
        "UPDATE calendar_entries SET request_id = :request_id WHERE id = :id",
        {"request_id": request_two, "id": entry_id},
    )
    assert _sqlstate(exc) == "23514"
    assert "calendar_entries.enduro_booking" in str(exc)
    assert (
        _scalar(
            url,
            "SELECT request_id FROM calendar_entries WHERE id = :id",
            {"id": entry_id},
        )
        == request_one
    )

    exc = _expect_integrity_error(
        url,
        "UPDATE calendar_entries SET booking_id = :booking_id WHERE id = :id",
        {"booking_id": booking_two, "id": entry_id},
    )
    assert _sqlstate(exc) == "23514"
    assert "calendar_entries.enduro_booking" in str(exc)
    assert (
        _scalar(
            url,
            "SELECT booking_id FROM calendar_entries WHERE id = :id",
            {"id": entry_id},
        )
        == booking_one
    )

    exc = _expect_integrity_error(
        url,
        "UPDATE bookings SET request_id = :request_id WHERE id = :id",
        {"request_id": request_three, "id": booking_one},
    )
    assert _sqlstate(exc) == "23514"
    assert "bookings.request_id must match linked" in str(exc)
    assert (
        _scalar(
            url,
            "SELECT request_id FROM bookings WHERE id = :id",
            {"id": booking_one},
        )
        == request_one
    )

    manual_entry_id = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_note",
    )
    exc = _expect_integrity_error(
        url,
        """
        UPDATE calendar_entries
        SET entry_type = 'enduro_booking',
            request_id = :request_id,
            booking_id = :booking_id
        WHERE id = :id
        """,
        {
            "request_id": request_one,
            "booking_id": booking_two,
            "id": manual_entry_id,
        },
    )
    assert _sqlstate(exc) == "23514"
    assert "calendar_entries.enduro_booking" in str(exc)
    assert (
        _scalar(
            url,
            "SELECT entry_type FROM calendar_entries WHERE id = :id",
            {"id": manual_entry_id},
        )
        == "manual_note"
    )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO calendar_entries
            (id, entry_type, request_id, booking_id, location_id, status)
        VALUES
            (:id, 'enduro_booking', :request_id, :booking_id, :location_id,
             'tentative')
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_one,
            "booking_id": uuid.uuid4(),
            "location_id": ids["location"],
        },
    )
    assert _sqlstate(exc) == "23503"
    assert "fk_calendar_entries_booking_id_bookings" in str(exc)


def test_manual_block_reservation_source_link_is_enforced(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_base(url)
    request_one = _insert_request(url, ids)
    booking = _insert_booking(url, request_one)
    manual_note_entry = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_note",
    )
    manual_unit_entry = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_unit_block",
    )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, calendar_entry_id)
        VALUES
            (:id, :unit_id,
             '[2026-06-01T10:00:00+00:00,2026-06-01T12:00:00+00:00)',
             'manual_block', :calendar_entry_id)
        """,
        {
            "id": uuid.uuid4(),
            "unit_id": _insert_unit(url, ids),
            "calendar_entry_id": manual_note_entry,
        },
    )
    assert _sqlstate(exc) == "23514"
    assert "manual_block reservation requires" in str(exc)
    assert _scalar(url, "SELECT count(*) FROM motorcycle_reservations") == 0

    reservation_id = _insert_reservation(
        url,
        unit_id=_insert_unit(url, ids),
        source_type="manual_block",
        calendar_entry_id=manual_unit_entry,
    )

    exc = _expect_integrity_error(
        url,
        "UPDATE motorcycle_reservations "
        "SET calendar_entry_id = :calendar_entry_id WHERE id = :id",
        {"calendar_entry_id": manual_note_entry, "id": reservation_id},
    )
    assert _sqlstate(exc) == "23514"
    assert "manual_block reservation requires" in str(exc)
    assert (
        _scalar(
            url,
            "SELECT calendar_entry_id FROM motorcycle_reservations "
            "WHERE id = :id",
            {"id": reservation_id},
        )
        == manual_unit_entry
    )

    enduro_reservation_id = _insert_reservation(
        url,
        unit_id=_insert_unit(url, ids),
        source_type="enduro_booking",
        booking_id=booking,
    )
    exc = _expect_integrity_error(
        url,
        """
        UPDATE motorcycle_reservations
        SET source_type = 'manual_block',
            booking_id = NULL,
            calendar_entry_id = :calendar_entry_id
        WHERE id = :id
        """,
        {"calendar_entry_id": manual_note_entry, "id": enduro_reservation_id},
    )
    assert _sqlstate(exc) == "23514"
    assert "manual_block reservation requires" in str(exc)
    assert (
        _scalar(
            url,
            "SELECT source_type FROM motorcycle_reservations WHERE id = :id",
            {"id": enduro_reservation_id},
        )
        == "enduro_booking"
    )

    _execute(
        url,
        """
        UPDATE motorcycle_reservations
        SET source_type = 'manual_block',
            booking_id = NULL,
            calendar_entry_id = :calendar_entry_id
        WHERE id = :id
        """,
        {"calendar_entry_id": manual_unit_entry, "id": enduro_reservation_id},
    )
    assert (
        _scalar(
            url,
            "SELECT source_type FROM motorcycle_reservations WHERE id = :id",
            {"id": enduro_reservation_id},
        )
        == "manual_block"
    )

    exc = _expect_integrity_error(
        url,
        "UPDATE calendar_entries SET entry_type = 'manual_note' WHERE id = :id",
        {"id": manual_unit_entry},
    )
    assert _sqlstate(exc) == "23514"
    assert "manual_unit_block is referenced" in str(exc)
    assert (
        _scalar(
            url,
            "SELECT entry_type FROM calendar_entries WHERE id = :id",
            {"id": manual_unit_entry},
        )
        == "manual_unit_block"
    )

    exc = _expect_integrity_error(
        url,
        "UPDATE calendar_entries "
        "SET entry_type = 'service_visit', request_id = :request_id "
        "WHERE id = :id",
        {"request_id": request_one, "id": manual_unit_entry},
    )
    assert _sqlstate(exc) == "23514"
    assert "manual_unit_block is referenced" in str(exc)

    released_entry = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_unit_block",
    )
    _insert_reservation(
        url,
        unit_id=_insert_unit(url, ids),
        source_type="manual_block",
        calendar_entry_id=released_entry,
        released_at="2026-06-01T11:00:00+00:00",
    )
    exc = _expect_integrity_error(
        url,
        "UPDATE calendar_entries SET entry_type = 'manual_note' WHERE id = :id",
        {"id": released_entry},
    )
    assert _sqlstate(exc) == "23514"
    assert "manual_unit_block is referenced" in str(exc)
    assert (
        _scalar(
            url,
            "SELECT entry_type FROM calendar_entries WHERE id = :id",
            {"id": released_entry},
        )
        == "manual_unit_block"
    )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, calendar_entry_id)
        VALUES
            (:id, :unit_id,
             '[2026-06-01T10:00:00+00:00,2026-06-01T12:00:00+00:00)',
             'manual_block', :calendar_entry_id)
        """,
        {
            "id": uuid.uuid4(),
            "unit_id": _insert_unit(url, ids),
            "calendar_entry_id": uuid.uuid4(),
        },
    )
    assert _sqlstate(exc) == "23503"
    assert (
        "fk_motorcycle_reservations_calendar_entry_id_calendar_entries"
        in str(exc)
    )


def test_triggers_act_immediately_inside_one_transaction(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_base(url)
    request_one = _insert_request(url, ids)
    request_two = _insert_request(url, ids)
    booking = _insert_booking(url, request_one)
    entry_id = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="enduro_booking",
        request_id=request_one,
        booking_id=booking,
    )

    async def create_valid_rows_in_one_transaction() -> tuple[uuid.UUID, uuid.UUID]:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                block_entry_id = uuid.uuid4()
                reservation_id = uuid.uuid4()
                await connection.execute(
                    text(
                        """
                        INSERT INTO calendar_entries
                            (id, entry_type, location_id, status)
                        VALUES (:id, 'manual_unit_block', :location_id,
                                'tentative')
                        """
                    ),
                    {"id": block_entry_id, "location_id": ids["location"]},
                )
                unit_id = uuid.uuid4()
                await connection.execute(
                    text(
                        """
                        INSERT INTO motorcycle_units
                            (id, model_id, unit_code)
                        VALUES (:id, :model_id, :unit_code)
                        """
                    ),
                    {
                        "id": unit_id,
                        "model_id": ids["model"],
                        "unit_code": f"C01-UNIT-{unit_id.hex[:12]}",
                    },
                )
                await connection.execute(
                    text(
                        """
                        INSERT INTO motorcycle_reservations
                            (id, unit_id, period, source_type,
                             calendar_entry_id)
                        VALUES
                            (:id, :unit_id,
                             '[2026-06-01T10:00:00+00:00,'
                             '2026-06-01T12:00:00+00:00)',
                             'manual_block', :calendar_entry_id)
                        """
                    ),
                    {
                        "id": reservation_id,
                        "unit_id": unit_id,
                        "calendar_entry_id": block_entry_id,
                    },
                )
            return block_entry_id, reservation_id
        finally:
            await engine.dispose()

    block_entry_id, reservation_id = asyncio.run(
        create_valid_rows_in_one_transaction()
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM motorcycle_reservations WHERE id = :id",
            {"id": reservation_id},
        )
        == 1
    )
    assert (
        _scalar(
            url,
            "SELECT entry_type FROM calendar_entries WHERE id = :id",
            {"id": block_entry_id},
        )
        == "manual_unit_block"
    )

    async def fail_invalid_update_in_one_transaction() -> IntegrityError:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            try:
                async with engine.begin() as connection:
                    await connection.execute(
                        text(
                            "UPDATE bookings SET request_id = :request_id "
                            "WHERE id = :id"
                        ),
                        {"request_id": request_two, "id": booking},
                    )
                    await connection.execute(
                        text(
                            "UPDATE calendar_entries "
                            "SET request_id = :request_id WHERE id = :id"
                        ),
                        {"request_id": request_two, "id": entry_id},
                    )
            except IntegrityError as exc:
                return exc
        finally:
            await engine.dispose()
        raise AssertionError("Expected immediate trigger failure")

    exc = asyncio.run(fail_invalid_update_in_one_transaction())
    assert _sqlstate(exc) == "23514"
    assert (
        _scalar(
            url,
            "SELECT request_id FROM bookings WHERE id = :id",
            {"id": booking},
        )
        == request_one
    )
    assert (
        _scalar(
            url,
            "SELECT request_id FROM calendar_entries WHERE id = :id",
            {"id": entry_id},
        )
        == request_one
    )


def test_preflight_rejects_existing_booking_request_mismatch_without_changes(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0009")
    url = fresh_database_url
    ids = _seed_base(url)
    request_one = _insert_request(url, ids)
    request_two = _insert_request(url, ids)
    booking_two = _insert_booking(url, request_two)
    entry_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO calendar_entries
            (id, entry_type, request_id, booking_id, location_id, status)
        VALUES
            (:id, 'enduro_booking', :request_id, :booking_id, :location_id,
             'tentative')
        """,
        {
            "id": entry_id,
            "request_id": request_one,
            "booking_id": booking_two,
            "location_id": ids["location"],
        },
    )

    with pytest.raises((CommandError, SQLAlchemyError)) as exc_info:
        upgrade_database(url, "0010")

    message = _exception_chain_text(exc_info.value)
    assert (
        "calendar_entries/booking request mismatches: 1" in message
    )
    assert (
        "manual_block reservations referencing "
        "non-manual_unit_block entries: 0"
    ) in message
    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0009"
    assert (
        _scalar(
            url,
            "SELECT to_regprocedure("
            "'public.enforce_calendar_entry_cross_links()')",
        )
        is None
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM calendar_entries WHERE id = :id",
            {"id": entry_id},
        )
        == 1
    )
    assert (
        _scalar(
            url,
            "SELECT request_id FROM calendar_entries WHERE id = :id",
            {"id": entry_id},
        )
        == request_one
    )
    assert (
        _scalar(
            url,
            "SELECT booking_id FROM calendar_entries WHERE id = :id",
            {"id": entry_id},
        )
        == booking_two
    )


def test_preflight_rejects_existing_manual_block_mismatch_without_changes(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0009")
    url = fresh_database_url
    ids = _seed_base(url)
    manual_note_entry = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_note",
    )
    reservation_id = _insert_reservation(
        url,
        unit_id=_insert_unit(url, ids),
        source_type="manual_block",
        calendar_entry_id=manual_note_entry,
    )

    with pytest.raises((CommandError, SQLAlchemyError)) as exc_info:
        upgrade_database(url, "0010")

    message = _exception_chain_text(exc_info.value)
    assert (
        "calendar_entries/booking request mismatches: 0" in message
    )
    assert (
        "manual_block reservations referencing "
        "non-manual_unit_block entries: 1"
    ) in message
    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0009"
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM motorcycle_reservations WHERE id = :id",
            {"id": reservation_id},
        )
        == 1
    )
    assert (
        _scalar(
            url,
            "SELECT calendar_entry_id FROM motorcycle_reservations "
            "WHERE id = :id",
            {"id": reservation_id},
        )
        == manual_note_entry
    )
    assert (
        _scalar(
            url,
            "SELECT entry_type FROM calendar_entries WHERE id = :id",
            {"id": manual_note_entry},
        )
        == "manual_note"
    )


def test_downgrade_0010_to_0009_and_reupgrade(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_base(url)
    request_one = _insert_request(url, ids)
    booking = _insert_booking(url, request_one)
    _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="enduro_booking",
        request_id=request_one,
        booking_id=booking,
    )
    manual_unit_entry = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_unit_block",
    )
    _insert_reservation(
        url,
        unit_id=_insert_unit(url, ids),
        source_type="manual_block",
        calendar_entry_id=manual_unit_entry,
    )

    downgrade_database(url, "0009")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0009"
    assert _scalar(url, "SELECT count(*) FROM calendar_entries") == 2
    assert _scalar(url, "SELECT count(*) FROM motorcycle_reservations") == 1
    for function in (
        "enforce_calendar_entry_cross_links",
        "enforce_booking_calendar_links",
        "enforce_reservation_source_links",
    ):
        assert (
            _scalar(
                url,
                "SELECT to_regprocedure(:name)",
                {"name": f"public.{function}()"},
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
                  'trg_calendar_entries_cross_links',
                  'trg_bookings_calendar_links',
                  'trg_motorcycle_reservations_source_links'
              )
            """,
        )
        == 0
    )

    bad_entry = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_note",
    )
    bad_reservation = _insert_reservation(
        url,
        unit_id=_insert_unit(url, ids),
        source_type="manual_block",
        calendar_entry_id=bad_entry,
    )
    with pytest.raises((CommandError, SQLAlchemyError)) as exc_info:
        upgrade_database(url, "0010")
    assert "non-manual_unit_block entries: 1" in _exception_chain_text(
        exc_info.value
    )
    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0009"
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM motorcycle_reservations WHERE id = :id",
            {"id": bad_reservation},
        )
        == 1
    )

    _execute(
        url,
        "DELETE FROM motorcycle_reservations WHERE id = :id",
        {"id": bad_reservation},
    )
    upgrade_database(url, "0010")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0010"
    assert _scalar(url, "SELECT count(*) FROM calendar_entries") == 3
    assert _scalar(url, "SELECT count(*) FROM motorcycle_reservations") == 1
    exc = _expect_integrity_error(
        url,
        "UPDATE calendar_entries SET entry_type = 'manual_note' WHERE id = :id",
        {"id": manual_unit_entry},
    )
    assert _sqlstate(exc) == "23514"


def test_downgrade_to_0008_and_reupgrade_to_0010(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_base(url)
    request_one = _insert_request(url, ids)
    booking = _insert_booking(url, request_one)
    _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="enduro_booking",
        request_id=request_one,
        booking_id=booking,
    )

    downgrade_database(url, "0008")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0008"
    assert _scalar(url, "SELECT count(*) FROM calendar_entries") == 1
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
            "SELECT to_regprocedure("
            "'public.enforce_booking_calendar_links()')",
        )
        is None
    )

    upgrade_database(url, "head")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0011"
    assert _scalar(url, "SELECT count(*) FROM calendar_entries") == 1
    request_two = _insert_request(url, ids)
    exc = _expect_integrity_error(
        url,
        "UPDATE bookings SET request_id = :request_id WHERE id = :id",
        {"request_id": request_two, "id": booking},
    )
    assert _sqlstate(exc) == "23514"
    assert "bookings.request_id must match linked" in str(exc)
