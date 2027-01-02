"""Integration tests for D-087 Phase 5 schema, constraints and migrations."""

from __future__ import annotations

import asyncio
from itertools import count
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

PHASE2_TABLES = {
    "locations",
    "sources",
    "motorcycle_models",
    "motorcycle_model_images",
    "motorcycle_units",
}
PHASE3_TABLES = {"clients", "admin_users"}
PHASE4_TABLES = {
    "request_number_sequences",
    "requests",
    "request_drafts",
    "enduro_details",
    "service_details",
    "request_participants",
    "request_motorcycles",
    "request_price_lines",
    "request_finance",
    "request_status_history",
}
PHASE5_TABLES = {
    "bookings",
    "calendar_entries",
    "motorcycle_reservations",
    "booking_status_history",
}

PHASE6_TABLES = {
    "request_finance_history",
    "payments",
    "payment_history",
    "payment_refunds",
    "payment_refund_history",
    "receipts",
    "receipt_group_history",
}
PHASE5_INDEXES = {
    "ix_calendar_entries_request_id",
    "ix_calendar_entries_location_id_start_at",
    "ix_motorcycle_reservations_unit_id",
    "ix_motorcycle_reservations_booking_id",
    "ix_motorcycle_reservations_calendar_entry_id",
    "ix_booking_status_history_booking_id_changed_at",
    "ix_booking_status_history_changed_by_admin_id",
}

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


def _scalar(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> object:
    rows = _fetchall(url, statement, params)
    assert len(rows) == 1 and len(rows[0]) == 1
    return rows[0][0]


def _text(value: object) -> str:
    if isinstance(value, bytes):
        return value.decode()
    return str(value)


def _sqlstate(exc: IntegrityError) -> str | None:
    candidates = [
        exc.orig,
        getattr(exc.orig, "__cause__", None),
    ]
    for candidate in candidates:
        code = getattr(candidate, "sqlstate", None)
        if code is not None:
            return str(code)
    return None


def _next_public_no() -> str:
    return f"2026-{next(_REQUEST_COUNTER):06d}"


def _seed_dependencies(url: URL) -> dict[str, uuid.UUID]:
    ids = {
        "location": uuid.uuid4(),
        "source": uuid.uuid4(),
        "client": uuid.uuid4(),
        "admin": uuid.uuid4(),
        "model": uuid.uuid4(),
        "unit": uuid.uuid4(),
    }
    _execute_many(
        url,
        [
            (
                """
                INSERT INTO locations
                    (id, code, name, address_line, timezone)
                VALUES (:id, 'phase5_location', 'Phase 5 location', 'Address',
                        'Europe/Moscow')
                """,
                {"id": ids["location"]},
            ),
            (
                """
                INSERT INTO sources (id, code, title)
                VALUES (:id, 'phase5_source', 'Phase 5 source')
                """,
                {"id": ids["source"]},
            ),
            (
                "INSERT INTO clients (id, first_name) VALUES (:id, 'Phase 5 Client')",
                {"id": ids["client"]},
            ),
            (
                """
                INSERT INTO admin_users (id, login, password_hash, role)
                VALUES (:id, 'phase5_admin', 'hash', 'admin')
                """,
                {"id": ids["admin"]},
            ),
            (
                """
                INSERT INTO motorcycle_models
                    (id, model_key, title, hourly_price)
                VALUES (:id, 'phase5_model', 'Phase 5 Model', 1000.00)
                """,
                {"id": ids["model"]},
            ),
            (
                """
                INSERT INTO motorcycle_units (id, model_id, unit_code)
                VALUES (:id, :model_id, 'PHASE5-UNIT-01')
                """,
                {"id": ids["unit"], "model_id": ids["model"]},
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
            "unit_code": f"PHASE5-UNIT-{unit_id.hex[:12]}",
        },
    )
    return unit_id


def _insert_request(
    url: URL,
    ids: dict[str, uuid.UUID],
    *,
    direction: str = "service",
    status: str = "new",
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
             :location_id, :status, :created_by_admin_id)
        """,
        {
            "id": request_id,
            "public_no": _next_public_no(),
            "direction": direction,
            "source_id": ids["source"],
            "client_id": ids["client"],
            "location_id": ids["location"],
            "status": status,
            "created_by_admin_id": ids["admin"],
        },
    )
    return request_id


def _insert_booking(
    url: URL,
    request_id: uuid.UUID,
    *,
    status: str = "tentative",
    confirmed_by: uuid.UUID | None = None,
    confirmed_at: str | None = None,
    paid_start: str = "2026-06-01T10:00:00+00:00",
    paid_end: str = "2026-06-01T12:00:00+00:00",
) -> uuid.UUID:
    booking_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO bookings
            (id, request_id, paid_start, paid_end, status, confirmed_by,
             confirmed_at)
        VALUES
            (:id, :request_id, CAST(CAST(:paid_start AS text) AS timestamptz),
             CAST(CAST(:paid_end AS text) AS timestamptz), :status,
             CAST(:confirmed_by AS uuid), CAST(CAST(:confirmed_at AS text) AS timestamptz))
        """,
        {
            "id": booking_id,
            "request_id": request_id,
            "paid_start": paid_start,
            "paid_end": paid_end,
            "status": status,
            "confirmed_by": confirmed_by,
            "confirmed_at": confirmed_at,
        },
    )
    return booking_id


def _insert_calendar_entry(
    url: URL,
    *,
    location_id: uuid.UUID,
    entry_type: str,
    status: str = "tentative",
    request_id: uuid.UUID | None = None,
    booking_id: uuid.UUID | None = None,
    start_at: str | None = None,
    end_at: str | None = None,
) -> uuid.UUID:
    entry_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO calendar_entries
            (id, entry_type, request_id, booking_id, location_id, start_at,
             end_at, status)
        VALUES
            (:id, :entry_type, CAST(:request_id AS uuid),
             CAST(:booking_id AS uuid), :location_id,
             CAST(CAST(:start_at AS text) AS timestamptz), CAST(CAST(:end_at AS text) AS timestamptz),
             :status)
        """,
        {
            "id": entry_id,
            "entry_type": entry_type,
            "request_id": request_id,
            "booking_id": booking_id,
            "location_id": location_id,
            "start_at": start_at,
            "end_at": end_at,
            "status": status,
        },
    )
    return entry_id


def _insert_reservation(
    url: URL,
    *,
    unit_id: uuid.UUID | None,
    period: str | None,
    source_type: str = "enduro_booking",
    booking_id: uuid.UUID | None = None,
    calendar_entry_id: uuid.UUID | None = None,
    released_at: str | None = None,
) -> uuid.UUID:
    reservation_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, booking_id, calendar_entry_id,
             released_at)
        VALUES
            (:id, CAST(:unit_id AS uuid), CAST(CAST(:period AS text) AS tstzrange),
             :source_type, CAST(:booking_id AS uuid),
             CAST(:calendar_entry_id AS uuid),
             CAST(CAST(:released_at AS text) AS timestamptz))
        """,
        {
            "id": reservation_id,
            "unit_id": unit_id,
            "period": period,
            "source_type": source_type,
            "booking_id": booking_id,
            "calendar_entry_id": calendar_entry_id,
            "released_at": released_at,
        },
    )
    return reservation_id


def _insert_history(
    url: URL,
    *,
    booking_id: uuid.UUID,
    to_status: str,
    from_status: str | None = None,
    changed_by_admin_id: uuid.UUID | None = None,
    comment: str | None = None,
) -> uuid.UUID:
    history_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO booking_status_history
            (id, booking_id, from_status, to_status, changed_by_admin_id,
             comment)
        VALUES
            (:id, :booking_id, :from_status, :to_status,
             CAST(:changed_by_admin_id AS uuid), :comment)
        """,
        {
            "id": history_id,
            "booking_id": booking_id,
            "from_status": from_status,
            "to_status": to_status,
            "changed_by_admin_id": changed_by_admin_id,
            "comment": comment,
        },
    )
    return history_id


def _create_booking_with_request(
    url: URL,
    ids: dict[str, uuid.UUID],
    **booking_kwargs: object,
) -> tuple[uuid.UUID, uuid.UUID]:
    request_id = _insert_request(url, ids)
    booking_id = _insert_booking(url, request_id, **booking_kwargs)
    return request_id, booking_id


def test_phase_5_tables_columns_types_and_defaults(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    tables = {
        row[0]
        for row in _fetchall(
            url,
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'",
        )
    }
    assert tables == (
        PHASE2_TABLES
        | PHASE3_TABLES
        | PHASE4_TABLES
        | PHASE5_TABLES
        | PHASE6_TABLES
        | {"alembic_version"}
    )

    columns = _fetchall(
        url,
        """
        SELECT table_name, column_name, data_type, udt_name, is_nullable,
               column_default
        FROM information_schema.columns
        WHERE table_schema = 'public'
        """,
    )
    by_table: dict[str, dict[str, tuple]] = {}
    for row in columns:
        if row[0] in PHASE5_TABLES:
            by_table.setdefault(row[0], {})[row[1]] = row

    expected: dict[str, dict[str, tuple[str, str, str]]] = {
        "bookings": {
            "id": ("uuid", "NO", "none"),
            "request_id": ("uuid", "NO", "none"),
            "paid_start": ("timestamp with time zone", "NO", "none"),
            "paid_end": ("timestamp with time zone", "NO", "none"),
            "status": ("text", "NO", "none"),
            "confirmed_by": ("uuid", "YES", "none"),
            "confirmed_at": ("timestamp with time zone", "YES", "none"),
            "created_at": ("timestamp with time zone", "NO", "now"),
            "updated_at": ("timestamp with time zone", "NO", "now"),
        },
        "calendar_entries": {
            "id": ("uuid", "NO", "none"),
            "entry_type": ("text", "NO", "none"),
            "request_id": ("uuid", "YES", "none"),
            "booking_id": ("uuid", "YES", "none"),
            "location_id": ("uuid", "NO", "none"),
            "start_at": ("timestamp with time zone", "YES", "none"),
            "end_at": ("timestamp with time zone", "YES", "none"),
            "status": ("text", "NO", "none"),
            "created_at": ("timestamp with time zone", "NO", "now"),
            "updated_at": ("timestamp with time zone", "NO", "now"),
        },
        "motorcycle_reservations": {
            "id": ("uuid", "NO", "none"),
            "unit_id": ("uuid", "NO", "none"),
            "period": ("tstzrange", "NO", "none"),
            "source_type": ("text", "NO", "none"),
            "booking_id": ("uuid", "YES", "none"),
            "calendar_entry_id": ("uuid", "YES", "none"),
            "released_at": ("timestamp with time zone", "YES", "none"),
            "created_at": ("timestamp with time zone", "NO", "now"),
        },
        "booking_status_history": {
            "id": ("uuid", "NO", "none"),
            "booking_id": ("uuid", "NO", "none"),
            "from_status": ("text", "YES", "none"),
            "to_status": ("text", "NO", "none"),
            "changed_at": ("timestamp with time zone", "NO", "now"),
            "changed_by_admin_id": ("uuid", "YES", "none"),
            "comment": ("text", "YES", "none"),
        },
    }

    for table_name, expected_columns in expected.items():
        actual = by_table[table_name]
        assert set(actual) == set(expected_columns)
        for column_name, (type_name, nullable, default_kind) in (
            expected_columns.items()
        ):
            data_type, udt_name, actual_nullable, actual_default = actual[
                column_name
            ][2:6]
            actual_type = (
                _text(udt_name) if type_name == "tstzrange" else _text(data_type)
            )
            assert actual_type == type_name, (table_name, column_name)
            assert _text(actual_nullable) == nullable, (table_name, column_name)
            if default_kind == "none":
                assert actual_default is None, (table_name, column_name)
            else:
                assert actual_default is not None, (table_name, column_name)
                assert "now()" in _text(actual_default).lower()


def test_phase_5_constraints_indexes_trigger_and_no_seed_rows(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    constraints = _fetchall(
        url,
        """
        SELECT conrelid::regclass::text, conname, contype
        FROM pg_constraint
        WHERE connamespace = 'public'::regnamespace
          AND contype <> 't'
        """,
    )
    by_table: dict[str, dict[str, str]] = {}
    for table, name, kind in constraints:
        if table in PHASE5_TABLES:
            by_table.setdefault(table, {})[name] = _text(kind)

    assert by_table == {
        "bookings": {
            "pk_bookings": "p",
            "uq_bookings_request_id": "u",
            "fk_bookings_request_id_requests": "f",
            "fk_bookings_confirmed_by_admin_users": "f",
            "ck_bookings_paid_end_after_start": "c",
            "ck_bookings_status": "c",
        },
        "calendar_entries": {
            "pk_calendar_entries": "p",
            "uq_calendar_entries_booking_id": "u",
            "fk_calendar_entries_request_id_requests": "f",
            "fk_calendar_entries_booking_id_bookings": "f",
            "fk_calendar_entries_location_id_locations": "f",
            "ck_calendar_entries_entry_type": "c",
            "ck_calendar_entries_status": "c",
            "ck_calendar_entries_type_links": "c",
            "ck_calendar_entries_time_bounds_paired": "c",
            "ck_calendar_entries_end_after_start": "c",
        },
        "motorcycle_reservations": {
            "pk_motorcycle_reservations": "p",
            "fk_motorcycle_reservations_unit_id_motorcycle_units": "f",
            "fk_motorcycle_reservations_booking_id_bookings": "f",
            "fk_motorcycle_reservations_calendar_entry_id_calendar_entries": "f",
            "ck_motorcycle_reservations_source_type": "c",
            "ck_motorcycle_reservations_source_links": "c",
            "ck_motorcycle_reservations_period_nonempty_half_open": "c",
            "ex_motorcycle_reservations_unit_period": "x",
        },
        "booking_status_history": {
            "pk_booking_status_history": "p",
            "fk_booking_status_history_booking_id_bookings": "f",
            "fk_booking_status_history_changed_by_admin_id_admin_users": "f",
            "ck_booking_status_history_from_status": "c",
            "ck_booking_status_history_to_status": "c",
        },
    }

    indexes = {
        (row[0], _text(row[1])): _text(row[2])
        for row in _fetchall(
            url,
            """
            SELECT tablename, indexname, indexdef
            FROM pg_indexes
            WHERE schemaname = 'public'
            """,
        )
        if row[0] in PHASE5_TABLES
    }
    assert set(indexes) == {
        ("bookings", "pk_bookings"),
        ("bookings", "uq_bookings_request_id"),
        ("calendar_entries", "pk_calendar_entries"),
        ("calendar_entries", "uq_calendar_entries_booking_id"),
        ("calendar_entries", "ix_calendar_entries_request_id"),
        ("calendar_entries", "ix_calendar_entries_location_id_start_at"),
        ("motorcycle_reservations", "pk_motorcycle_reservations"),
        ("motorcycle_reservations", "ex_motorcycle_reservations_unit_period"),
        ("motorcycle_reservations", "ix_motorcycle_reservations_unit_id"),
        ("motorcycle_reservations", "ix_motorcycle_reservations_booking_id"),
        (
            "motorcycle_reservations",
            "ix_motorcycle_reservations_calendar_entry_id",
        ),
        ("booking_status_history", "pk_booking_status_history"),
        (
            "booking_status_history",
            "ix_booking_status_history_booking_id_changed_at",
        ),
        (
            "booking_status_history",
            "ix_booking_status_history_changed_by_admin_id",
        ),
    }
    assert PHASE5_INDEXES <= {name for _, name in indexes}
    booking_index = indexes[
        ("motorcycle_reservations", "ix_motorcycle_reservations_booking_id")
    ].lower()
    entry_index = indexes[
        (
            "motorcycle_reservations",
            "ix_motorcycle_reservations_calendar_entry_id",
        )
    ].lower()
    exclusion_index = indexes[
        ("motorcycle_reservations", "ex_motorcycle_reservations_unit_period")
    ].lower()
    assert "where (booking_id is not null)" in booking_index
    assert "where (calendar_entry_id is not null)" in entry_index
    assert "using gist" in exclusion_index
    assert "released_at is null" in exclusion_index

    triggers = _fetchall(
        url,
        """
        SELECT c.relname, t.tgname
        FROM pg_trigger t
        JOIN pg_class c ON c.oid = t.tgrelid
        WHERE NOT t.tgisinternal
          AND c.relname = ANY(:tables)
        """,
        {"tables": list(PHASE5_TABLES)},
    )
    assert {(_text(row[0]), _text(row[1])) for row in triggers} == {
        ("booking_status_history", "trg_booking_status_history_append_only"),
        (
            "booking_status_history",
            "trg_booking_status_history_truncate_guard",
        ),
        ("bookings", "trg_bookings_calendar_links"),
        ("calendar_entries", "trg_calendar_entries_cross_links"),
        (
            "motorcycle_reservations",
            "trg_motorcycle_reservations_source_links",
        ),
    }

    function_exists = _scalar(
        url,
        "SELECT to_regprocedure(:signature)",
        {"signature": "public.prevent_booking_status_history_mutation()"},
    )
    assert function_exists is not None

    for table in PHASE5_TABLES:
        assert _scalar(url, f"SELECT count(*) FROM {table}") == 0


def test_bookings_constraints_unique_and_references(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)

    request_id = _insert_request(url, ids)
    booking_id = _insert_booking(
        url,
        request_id,
        confirmed_by=ids["admin"],
        confirmed_at="2026-06-01T09:00:00+00:00",
    )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO bookings
            (id, request_id, paid_start, paid_end, status)
        VALUES
            (:id, :request_id, '2026-06-02T10:00:00+00:00',
             '2026-06-02T12:00:00+00:00', 'tentative')
        """,
        {"id": uuid.uuid4(), "request_id": request_id},
    )
    assert "uq_bookings_request_id" in str(exc)

    second_request = _insert_request(url, ids)
    for start, end, constraint in (
        ("2026-06-02T10:00:00+00:00", "2026-06-02T10:00:00+00:00", "ck_bookings_paid_end_after_start"),
        ("2026-06-02T12:00:00+00:00", "2026-06-02T10:00:00+00:00", "ck_bookings_paid_end_after_start"),
    ):
        exc = _expect_integrity_error(
            url,
            """
            INSERT INTO bookings
                (id, request_id, paid_start, paid_end, status)
            VALUES
                (:id, :request_id, CAST(CAST(:start AS text) AS timestamptz),
                 CAST(CAST(:end AS text) AS timestamptz), 'tentative')
            """,
            {
                "id": uuid.uuid4(),
                "request_id": second_request,
                "start": start,
                "end": end,
            },
        )
        assert constraint in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO bookings
            (id, request_id, paid_start, paid_end, status)
        VALUES
            (:id, :request_id, '2026-06-02T10:00:00+00:00',
             '2026-06-02T12:00:00+00:00', 'new')
        """,
        {"id": uuid.uuid4(), "request_id": second_request},
    )
    assert "ck_bookings_status" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        UPDATE bookings
        SET paid_end = '2026-06-01T09:00:00+00:00'
        WHERE id = :id
        """,
        {"id": booking_id},
    )
    assert "ck_bookings_paid_end_after_start" in str(exc)


def test_calendar_entries_link_matrix_time_checks_and_unique(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)

    entry_types = (
        "enduro_booking",
        "service_visit",
        "manual_note",
        "manual_unit_block",
    )
    valid_pairs = {
        "enduro_booking": (True, True),
        "service_visit": (True, False),
        "manual_note": (False, False),
        "manual_unit_block": (False, False),
    }

    for entry_type in entry_types:
        for has_request in (False, True):
            for has_booking in (False, True):
                request_id = None
                booking_id = None
                if has_request:
                    request_id = _insert_request(url, ids)
                if has_booking:
                    if entry_type == "enduro_booking" and has_request:
                        booking_id = _insert_booking(url, request_id)
                    else:
                        _, booking_id = _create_booking_with_request(url, ids)
                params = {
                    "id": uuid.uuid4(),
                    "entry_type": entry_type,
                    "request_id": request_id,
                    "booking_id": booking_id,
                    "location_id": ids["location"],
                }
                statement = """
                    INSERT INTO calendar_entries
                        (id, entry_type, request_id, booking_id, location_id,
                         status)
                    VALUES
                        (:id, :entry_type, :request_id, :booking_id,
                         :location_id, 'tentative')
                """
                if valid_pairs[entry_type] == (
                    has_request,
                    has_booking,
                ):
                    _execute(url, statement, params)
                else:
                    exc = _expect_integrity_error(url, statement, params)
                    assert "ck_calendar_entries_type_links" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO calendar_entries
            (id, entry_type, location_id, status)
        VALUES (:id, 'unknown_type', :location_id, 'tentative')
        """,
        {"id": uuid.uuid4(), "location_id": ids["location"]},
    )
    assert "ck_calendar_entries_entry_type" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO calendar_entries
            (id, entry_type, location_id, status)
        VALUES (:id, 'manual_note', :location_id, 'new')
        """,
        {"id": uuid.uuid4(), "location_id": ids["location"]},
    )
    assert "ck_calendar_entries_status" in str(exc)

    manual_params = {
        "id": uuid.uuid4(),
        "location_id": ids["location"],
    }
    for start_at, end_at, constraint in (
        (
            "2026-06-01T10:00:00+00:00",
            None,
            "ck_calendar_entries_time_bounds_paired",
        ),
        (
            None,
            "2026-06-01T12:00:00+00:00",
            "ck_calendar_entries_time_bounds_paired",
        ),
    ):
        exc = _expect_integrity_error(
            url,
            """
            INSERT INTO calendar_entries
                (id, entry_type, location_id, start_at, end_at, status)
            VALUES
                (:id, 'manual_note', :location_id,
                 CAST(CAST(:start_at AS text) AS timestamptz),
                 CAST(CAST(:end_at AS text) AS timestamptz), 'tentative')
            """,
            {
                **manual_params,
                "id": uuid.uuid4(),
                "start_at": start_at,
                "end_at": end_at,
            },
        )
        assert constraint in str(exc)

    for start_at, end_at in (
        ("2026-06-01T10:00:00+00:00", "2026-06-01T10:00:00+00:00"),
        ("2026-06-01T12:00:00+00:00", "2026-06-01T10:00:00+00:00"),
    ):
        exc = _expect_integrity_error(
            url,
            """
            INSERT INTO calendar_entries
                (id, entry_type, location_id, start_at, end_at, status)
            VALUES
                (:id, 'manual_note', :location_id,
                 CAST(CAST(:start_at AS text) AS timestamptz),
                 CAST(CAST(:end_at AS text) AS timestamptz), 'tentative')
            """,
            {
                **manual_params,
                "id": uuid.uuid4(),
                "start_at": start_at,
                "end_at": end_at,
            },
        )
        assert "ck_calendar_entries_end_after_start" in str(exc)

    _insert_calendar_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_note",
        start_at="2026-06-01T10:00:00+00:00",
        end_at="2026-06-01T12:00:00+00:00",
    )
    _insert_calendar_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_note",
    )
    _insert_calendar_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_note",
    )

    request_id, booking_id = _create_booking_with_request(url, ids)
    _insert_calendar_entry(
        url,
        location_id=ids["location"],
        entry_type="enduro_booking",
        request_id=request_id,
        booking_id=booking_id,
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
            "request_id": request_id,
            "booking_id": booking_id,
            "location_id": ids["location"],
        },
    )
    assert "uq_calendar_entries_booking_id" in str(exc)


def test_motorcycle_reservation_source_matrix_and_period_checks(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id, booking_id = _create_booking_with_request(url, ids)
    calendar_entry_id = _insert_calendar_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_unit_block",
    )

    valid_sources = {
        ("enduro_booking", True, False),
        ("manual_block", False, True),
    }

    for source_type in ("enduro_booking", "manual_block"):
        for has_booking in (False, True):
            for has_calendar_entry in (False, True):
                unit_id = _insert_unit(url, ids)
                params = {
                    "id": uuid.uuid4(),
                    "unit_id": unit_id,
                    "period": (
                        "[2026-06-01T10:00:00+00:00,"
                        "2026-06-01T12:00:00+00:00)"
                    ),
                    "source_type": source_type,
                    "booking_id": booking_id if has_booking else None,
                    "calendar_entry_id": (
                        calendar_entry_id if has_calendar_entry else None
                    ),
                }
                statement = """
                    INSERT INTO motorcycle_reservations
                        (id, unit_id, period, source_type, booking_id,
                         calendar_entry_id)
                    VALUES
                        (:id, :unit_id, CAST(CAST(:period AS text) AS tstzrange),
                         :source_type, :booking_id, :calendar_entry_id)
                """
                if (source_type, has_booking, has_calendar_entry) in valid_sources:
                    _execute(url, statement, params)
                else:
                    exc = _expect_integrity_error(url, statement, params)
                    assert "ck_motorcycle_reservations_source_links" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, booking_id)
        VALUES
            (:id, :unit_id, CAST(CAST(:period AS text) AS tstzrange), 'unknown',
             :booking_id)
        """,
        {
            "id": uuid.uuid4(),
            "unit_id": _insert_unit(url, ids),
            "period": (
                "[2026-06-01T10:00:00+00:00,2026-06-01T12:00:00+00:00)"
            ),
            "booking_id": booking_id,
        },
    )
    assert "ck_motorcycle_reservations_source" in str(exc)

    valid_periods = (
        "[2026-06-01T10:00:00+00:00,2026-06-01T12:00:00+00:00)",
        "[2026-06-01T10:00:00+00:00,infinity)",
    )
    for period in valid_periods:
        _insert_reservation(
            url,
            unit_id=_insert_unit(url, ids),
            period=period,
            booking_id=booking_id,
        )

    invalid_periods = (
        "[2026-06-01T10:00:00+00:00,2026-06-01T10:00:00+00:00)",
        "empty",
        "(2026-06-01T10:00:00+00:00,2026-06-01T12:00:00+00:00)",
        "[2026-06-01T10:00:00+00:00,2026-06-01T12:00:00+00:00]",
        "(2026-06-01T10:00:00+00:00,2026-06-01T12:00:00+00:00]",
    )
    for period in invalid_periods:
        exc = _expect_integrity_error(
            url,
            """
            INSERT INTO motorcycle_reservations
                (id, unit_id, period, source_type, booking_id)
            VALUES
                (:id, :unit_id, CAST(CAST(:period AS text) AS tstzrange),
                 'enduro_booking', :booking_id)
            """,
            {
                "id": uuid.uuid4(),
                "unit_id": _insert_unit(url, ids),
                "period": period,
                "booking_id": booking_id,
            },
        )
        assert "ck_motorcycle_reservations_period_nonempty_half_open" in str(
            exc
        )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, booking_id)
        VALUES
            (:id, :unit_id, NULL, 'enduro_booking', :booking_id)
        """,
        {
            "id": uuid.uuid4(),
            "unit_id": _insert_unit(url, ids),
            "booking_id": booking_id,
        },
    )
    assert "period" in str(exc).lower()


def test_motorcycle_reservation_exclusion_release_and_completion(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    unit_one = ids["unit"]
    unit_two = _insert_unit(url, ids)
    _, booking_id = _create_booking_with_request(url, ids)

    first_id = _insert_reservation(
        url,
        unit_id=unit_one,
        period="[2026-06-01T10:00:00+00:00,2026-06-01T12:00:00+00:00)",
        booking_id=booking_id,
    )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, booking_id)
        VALUES
            (:id, :unit_id,
             '[2026-06-01T11:00:00+00:00,2026-06-01T13:00:00+00:00)',
             'enduro_booking', :booking_id)
        """,
        {
            "id": uuid.uuid4(),
            "unit_id": unit_one,
            "booking_id": booking_id,
        },
    )
    assert "ex_motorcycle_reservations_unit_period" in str(exc)

    _insert_reservation(
        url,
        unit_id=unit_one,
        period="[2026-06-01T12:00:00+00:00,2026-06-01T14:00:00+00:00)",
        booking_id=booking_id,
    )
    _insert_reservation(
        url,
        unit_id=unit_two,
        period="[2026-06-01T10:00:00+00:00,2026-06-01T12:00:00+00:00)",
        booking_id=booking_id,
    )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, booking_id)
        VALUES
            (:id, :unit_id,
             '[2026-06-01T13:00:00+00:00,2026-06-01T15:00:00+00:00)',
             'enduro_booking', :booking_id)
        """,
        {
            "id": uuid.uuid4(),
            "unit_id": unit_one,
            "booking_id": booking_id,
        },
    )
    assert "ex_motorcycle_reservations_unit_period" in str(exc)

    _execute(
        url,
        """
        UPDATE motorcycle_reservations
        SET released_at = '2026-06-01T09:00:00+00:00'
        WHERE id = :id
        """,
        {"id": first_id},
    )
    _insert_reservation(
        url,
        unit_id=unit_one,
        period="[2026-06-01T10:30:00+00:00,2026-06-01T11:30:00+00:00)",
        booking_id=booking_id,
    )

    _insert_reservation(
        url,
        unit_id=unit_two,
        period="[2026-06-01T10:30:00+00:00,2026-06-01T11:30:00+00:00)",
        booking_id=booking_id,
        released_at="2026-06-01T09:00:00+00:00",
    )

    _execute(
        url,
        "UPDATE bookings SET status = 'completed' WHERE id = :id",
        {"id": booking_id},
    )
    assert _scalar(
        url,
        """
        SELECT released_at
        FROM motorcycle_reservations
        WHERE unit_id = :unit_id
          AND period = '[2026-06-01T12:00:00+00:00,2026-06-01T14:00:00+00:00)'
        """,
        {"unit_id": unit_one},
    ) is None
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, booking_id)
        VALUES
            (:id, :unit_id,
             '[2026-06-01T12:30:00+00:00,2026-06-01T13:30:00+00:00)',
             'enduro_booking', :booking_id)
        """,
        {
            "id": uuid.uuid4(),
            "unit_id": unit_one,
            "booking_id": booking_id,
        },
    )
    assert "ex_motorcycle_reservations_unit_period" in str(exc)


def test_booking_status_history_checks_and_append_only(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    _, booking_id = _create_booking_with_request(url, ids)

    first_id = _insert_history(
        url,
        booking_id=booking_id,
        to_status="tentative",
        changed_by_admin_id=ids["admin"],
        comment="created",
    )
    _insert_history(
        url,
        booking_id=booking_id,
        from_status="tentative",
        to_status="confirmed",
        changed_by_admin_id=ids["admin"],
    )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO booking_status_history
            (id, booking_id, from_status, to_status)
        VALUES (:id, :booking_id, 'new', 'confirmed')
        """,
        {"id": uuid.uuid4(), "booking_id": booking_id},
    )
    assert "ck_booking_status_history_from_status" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO booking_status_history
            (id, booking_id, from_status, to_status)
        VALUES (:id, :booking_id, 'tentative', 'new')
        """,
        {"id": uuid.uuid4(), "booking_id": booking_id},
    )
    assert "ck_booking_status_history_to_status" in str(exc)

    exc = _expect_integrity_error(
        url,
        "UPDATE booking_status_history SET comment = 'edited' WHERE id = :id",
        {"id": first_id},
    )
    assert _sqlstate(exc) == "23514"
    assert "booking_status_history is append-only" in str(exc)

    exc = _expect_integrity_error(
        url,
        "DELETE FROM booking_status_history WHERE id = :id",
        {"id": first_id},
    )
    assert _sqlstate(exc) == "23514"
    assert "booking_status_history is append-only" in str(exc)

    assert _scalar(
        url,
        "SELECT count(*) FROM booking_status_history WHERE booking_id = :id",
        {"id": booking_id},
    ) == 2


def test_phase_5_foreign_keys_reject_missing_parents(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids)
    booking_id = _insert_booking(url, request_id)
    second_request_id = _insert_request(url, ids)
    missing = uuid.uuid4()

    cases = [
        (
            """
            INSERT INTO bookings
                (id, request_id, paid_start, paid_end, status)
            VALUES (:id, :missing, '2026-06-02T10:00:00+00:00',
                    '2026-06-02T12:00:00+00:00', 'tentative')
            """,
            {"id": uuid.uuid4(), "missing": missing},
            "fk_bookings_request_id_requests",
        ),
        (
            """
            INSERT INTO bookings
                (id, request_id, paid_start, paid_end, status, confirmed_by)
            VALUES (:id, :request_id, '2026-06-02T10:00:00+00:00',
                    '2026-06-02T12:00:00+00:00', 'tentative', :missing)
            """,
            {
                "id": uuid.uuid4(),
                "request_id": second_request_id,
                "missing": missing,
            },
            "fk_bookings_confirmed_by_admin_users",
        ),
        (
            """
            INSERT INTO calendar_entries
                (id, entry_type, request_id, location_id, status)
            VALUES (:id, 'service_visit', :missing, :location_id, 'tentative')
            """,
            {
                "id": uuid.uuid4(),
                "missing": missing,
                "location_id": ids["location"],
            },
            "fk_calendar_entries_request_id_requests",
        ),
        (
            """
            INSERT INTO calendar_entries
                (id, entry_type, request_id, booking_id, location_id, status)
            VALUES (:id, 'enduro_booking', :request_id, :missing,
                    :location_id, 'tentative')
            """,
            {
                "id": uuid.uuid4(),
                "request_id": request_id,
                "missing": missing,
                "location_id": ids["location"],
            },
            "fk_calendar_entries_booking_id_bookings",
        ),
        (
            """
            INSERT INTO calendar_entries
                (id, entry_type, location_id, status)
            VALUES (:id, 'manual_note', :missing, 'tentative')
            """,
            {"id": uuid.uuid4(), "missing": missing},
            "fk_calendar_entries_location_id_locations",
        ),
        (
            """
            INSERT INTO motorcycle_reservations
                (id, unit_id, period, source_type, booking_id)
            VALUES (:id, :missing,
                    '[2026-06-02T10:00:00+00:00,2026-06-02T12:00:00+00:00)',
                    'enduro_booking', :booking_id)
            """,
            {"id": uuid.uuid4(), "missing": missing, "booking_id": booking_id},
            "fk_motorcycle_reservations_unit_id_motorcycle_units",
        ),
        (
            """
            INSERT INTO motorcycle_reservations
                (id, unit_id, period, source_type, booking_id)
            VALUES (:id, :unit_id,
                    '[2026-06-02T10:00:00+00:00,2026-06-02T12:00:00+00:00)',
                    'enduro_booking', :missing)
            """,
            {"id": uuid.uuid4(), "unit_id": ids["unit"], "missing": missing},
            "fk_motorcycle_reservations_booking_id_bookings",
        ),
        (
            """
            INSERT INTO motorcycle_reservations
                (id, unit_id, period, source_type, calendar_entry_id)
            VALUES (:id, :unit_id,
                    '[2026-06-02T10:00:00+00:00,2026-06-02T12:00:00+00:00)',
                    'manual_block', :missing)
            """,
            {"id": uuid.uuid4(), "unit_id": ids["unit"], "missing": missing},
            "fk_motorcycle_reservations_calendar_entry_id_calendar_entries",
        ),
        (
            """
            INSERT INTO booking_status_history
                (id, booking_id, to_status)
            VALUES (:id, :missing, 'tentative')
            """,
            {"id": uuid.uuid4(), "missing": missing},
            "fk_booking_status_history_booking_id_bookings",
        ),
        (
            """
            INSERT INTO booking_status_history
                (id, booking_id, to_status, changed_by_admin_id)
            VALUES (:id, :booking_id, 'tentative', :missing)
            """,
            {"id": uuid.uuid4(), "booking_id": booking_id, "missing": missing},
            "fk_booking_status_history_changed_by_admin_id_admin_users",
        ),
    ]
    for statement, params, constraint in cases:
        exc = _expect_integrity_error(url, statement, params)
        assert constraint in str(exc)


def test_phase_5_parent_deletes_are_restricted(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id, booking_id = _create_booking_with_request(
        url,
        ids,
        confirmed_by=ids["admin"],
    )
    _insert_calendar_entry(
        url,
        location_id=ids["location"],
        entry_type="enduro_booking",
        request_id=request_id,
        booking_id=booking_id,
    )
    manual_entry_id = _insert_calendar_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_unit_block",
    )
    isolated_location_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO locations (id, code, name, address_line, timezone)
        VALUES (:id, 'phase5_isolated_location', 'Isolated location',
                'Address', 'Europe/Moscow')
        """,
        {"id": isolated_location_id},
    )
    _insert_calendar_entry(
        url,
        location_id=isolated_location_id,
        entry_type="manual_note",
    )
    _insert_reservation(
        url,
        unit_id=ids["unit"],
        period="[2026-06-02T10:00:00+00:00,2026-06-02T12:00:00+00:00)",
        source_type="manual_block",
        calendar_entry_id=manual_entry_id,
    )
    _insert_history(
        url,
        booking_id=booking_id,
        to_status="tentative",
        changed_by_admin_id=ids["admin"],
    )
    isolated_admin_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO admin_users (id, login, password_hash, role)
        VALUES (:id, 'phase5_isolated_admin', 'hash', 'admin')
        """,
        {"id": isolated_admin_id},
    )
    _insert_history(
        url,
        booking_id=booking_id,
        to_status="confirmed",
        from_status="tentative",
        changed_by_admin_id=isolated_admin_id,
    )

    cases = [
        (
            "DELETE FROM locations WHERE id = :id",
            isolated_location_id,
            "fk_calendar_entries_location_id_locations",
        ),
        (
            "DELETE FROM motorcycle_units WHERE id = :id",
            ids["unit"],
            "fk_motorcycle_reservations_unit_id_motorcycle_units",
        ),
        (
            "DELETE FROM clients WHERE id = :id",
            ids["client"],
            "fk_requests_client_id_clients",
        ),
        (
            "DELETE FROM sources WHERE id = :id",
            ids["source"],
            "fk_requests_source_id_sources",
        ),
        (
            "DELETE FROM admin_users WHERE id = :id",
            ids["admin"],
            "fk_requests_created_by_admin_id_admin_users",
        ),
        (
            "DELETE FROM admin_users WHERE id = :id",
            isolated_admin_id,
            "fk_booking_status_history_changed_by_admin_id_admin_users",
        ),
        (
            "DELETE FROM bookings WHERE id = :id",
            booking_id,
            "fk_calendar_entries_booking_id_bookings",
        ),
        (
            "DELETE FROM calendar_entries WHERE id = :id",
            manual_entry_id,
            "fk_motorcycle_reservations_calendar_entry_id_calendar_entries",
        ),
    ]

    exc = _expect_integrity_error(
        url,
        "DELETE FROM requests WHERE id = :id",
        {"id": request_id},
    )
    assert "fk_bookings_request_id_requests" in str(exc)

    for statement, value, constraint in cases:
        exc = _expect_integrity_error(url, statement, {"id": value})
        assert constraint in str(exc)


def test_concurrent_overlapping_reservations_only_one_succeeds(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    _, booking_id = _create_booking_with_request(url, ids)
    overlap_unit = ids["unit"]
    adjacent_unit = _insert_unit(url, ids)

    async def try_insert(
        target_unit: uuid.UUID,
        period: str,
    ) -> bool:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            try:
                async with engine.begin() as connection:
                    await connection.execute(
                        text(
                            """
                            INSERT INTO motorcycle_reservations
                                (id, unit_id, period, source_type, booking_id)
                            VALUES
                                (:id, :unit_id,
                                 CAST(CAST(:period AS text) AS tstzrange),
                                 'enduro_booking', :booking_id)
                            """
                        ),
                        {
                            "id": uuid.uuid4(),
                            "unit_id": target_unit,
                            "period": period,
                            "booking_id": booking_id,
                        },
                    )
            except IntegrityError:
                return False
            return True
        finally:
            await engine.dispose()

    async def run_overlapping() -> list[bool]:
        return list(
            await asyncio.gather(
                try_insert(
                    overlap_unit,
                    "[2026-06-03T10:00:00+00:00,"
                    "2026-06-03T12:00:00+00:00)",
                ),
                try_insert(
                    overlap_unit,
                    "[2026-06-03T11:00:00+00:00,"
                    "2026-06-03T13:00:00+00:00)",
                ),
            )
        )

    overlapping = asyncio.run(run_overlapping())
    assert overlapping.count(True) == 1
    assert overlapping.count(False) == 1

    async def run_adjacent() -> list[bool]:
        return list(
            await asyncio.gather(
                try_insert(
                    adjacent_unit,
                    "[2026-06-03T14:00:00+00:00,"
                    "2026-06-03T15:00:00+00:00)",
                ),
                try_insert(
                    adjacent_unit,
                    "[2026-06-03T15:00:00+00:00,"
                    "2026-06-03T16:00:00+00:00)",
                ),
            )
        )

    adjacent = asyncio.run(run_adjacent())
    assert adjacent == [True, True]


def test_downgrade_0005_to_0004_and_reupgrade(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0005")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id, booking_id = _create_booking_with_request(
        url,
        ids,
        confirmed_by=ids["admin"],
    )
    _insert_calendar_entry(
        url,
        location_id=ids["location"],
        entry_type="enduro_booking",
        request_id=request_id,
        booking_id=booking_id,
    )
    _insert_reservation(
        url,
        unit_id=ids["unit"],
        period="[2026-06-04T10:00:00+00:00,2026-06-04T12:00:00+00:00)",
        booking_id=booking_id,
    )
    _insert_history(
        url,
        booking_id=booking_id,
        to_status="tentative",
        changed_by_admin_id=ids["admin"],
    )

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0005"
    for table in PHASE5_TABLES:
        assert _scalar(url, f"SELECT count(*) FROM {table}") == 1

    downgrade_database(url, "0004")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0004"
    for table in PHASE5_TABLES:
        assert (
            _scalar(
                url,
                "SELECT to_regclass(:name)",
                {"name": f"public.{table}"},
            )
            is None
        )
    assert (
        _scalar(
            url,
            "SELECT to_regproc(:name)",
            {"name": "public.prevent_booking_status_history_mutation"},
        )
        is None
    )
    assert (
        _scalar(
            url,
            "SELECT to_regclass(:name)",
            {"name": "public.ex_motorcycle_reservations_unit_period"},
        )
        is None
    )
    for table in PHASE2_TABLES | PHASE3_TABLES | PHASE4_TABLES:
        assert (
            _scalar(
                url,
                "SELECT to_regclass(:name)",
                {"name": f"public.{table}"},
            )
            is not None
        )
    assert _scalar(
        url,
        "SELECT count(*) FROM requests WHERE id = :id",
        {"id": request_id},
    ) == 1
    assert _scalar(
        url,
        "SELECT count(*) FROM locations WHERE id = :id",
        {"id": ids["location"]},
    ) == 1
    assert _scalar(
        url,
        "SELECT count(*) FROM admin_users WHERE id = :id",
        {"id": ids["admin"]},
    ) == 1
    assert _scalar(
        url,
        "SELECT count(*) FROM motorcycle_units WHERE id = :id",
        {"id": ids["unit"]},
    ) == 1
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM pg_extension WHERE extname = 'btree_gist'",
        )
        == 1
    )

    upgrade_database(url, "0005")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0005"
    for table in PHASE5_TABLES:
        assert _scalar(url, f"SELECT count(*) FROM {table}") == 0
    assert (
        _scalar(
            url,
            "SELECT to_regprocedure(:signature)",
            {"signature": "public.prevent_booking_status_history_mutation()"},
        )
        is not None
    )
    assert _scalar(
        url,
        """
        SELECT count(*)
        FROM pg_trigger t
        JOIN pg_class c ON c.oid = t.tgrelid
        WHERE t.tgname = 'trg_booking_status_history_append_only'
          AND c.relname = 'booking_status_history'
          AND NOT t.tgisinternal
        """,
    ) == 1
    indexes = {
        row[0]
        for row in _fetchall(
            url,
            """
            SELECT indexname
            FROM pg_indexes
            WHERE schemaname = 'public'
            """,
        )
    }
    assert PHASE5_INDEXES <= indexes
    assert "ex_motorcycle_reservations_unit_period" in indexes
    assert _scalar(
        url,
        "SELECT count(*) FROM requests WHERE id = :id",
        {"id": request_id},
    ) == 1
    assert _scalar(
        url,
        "SELECT count(*) FROM locations WHERE id = :id",
        {"id": ids["location"]},
    ) == 1

    new_booking_id = _insert_booking(url, request_id)
    _insert_reservation(
        url,
        unit_id=ids["unit"],
        period="[2026-06-04T10:00:00+00:00,2026-06-04T12:00:00+00:00)",
        booking_id=new_booking_id,
    )
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, booking_id)
        VALUES
            (:id, :unit_id,
             '[2026-06-04T11:00:00+00:00,2026-06-04T13:00:00+00:00)',
             'enduro_booking', :booking_id)
        """,
        {
            "id": uuid.uuid4(),
            "unit_id": ids["unit"],
            "booking_id": new_booking_id,
        },
    )
    assert "ex_motorcycle_reservations_unit_period" in str(exc)
