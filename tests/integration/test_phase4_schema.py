"""Integration tests for D-087 Phase 4 migration, constraints and triggers."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.db.request_numbering import RequestNumberExhausted, allocate_request_number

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
    return _expect_integrity_error_many(url, [(statement, params or {})])


def _expect_integrity_error_many(
    url: URL,
    statements: list[tuple[str, dict[str, object]]],
) -> IntegrityError:
    async def run() -> IntegrityError:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            try:
                async with engine.begin() as connection:
                    for statement, params in statements:
                        await connection.execute(text(statement), params)
            except IntegrityError as exc:
                return exc
        finally:
            await engine.dispose()
        raise AssertionError(f"Expected IntegrityError for: {statements}")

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


def _seed_request_dependencies(url: URL) -> dict[str, uuid.UUID]:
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
                INSERT INTO locations
                    (id, code, name, address_line, timezone)
                VALUES (:id, 'test_location', 'Test location', 'Address',
                        'Europe/Moscow')
                """,
                {"id": ids["location"]},
            ),
            (
                """
                INSERT INTO sources (id, code, title)
                VALUES (:id, 'test_source', 'Test source')
                """,
                {"id": ids["source"]},
            ),
            (
                "INSERT INTO clients (id, first_name) VALUES (:id, 'Test Client')",
                {"id": ids["client"]},
            ),
            (
                """
                INSERT INTO admin_users (id, login, password_hash, role)
                VALUES (:id, 'test_admin', 'hash', 'admin')
                """,
                {"id": ids["admin"]},
            ),
            (
                """
                INSERT INTO motorcycle_models
                    (id, model_key, title, hourly_price)
                VALUES (:id, 'test_model', 'Test Model', 1000.00)
                """,
                {"id": ids["model"]},
            ),
        ],
    )
    return ids


def _insert_request(
    url: URL,
    ids: dict[str, uuid.UUID],
    *,
    request_id: uuid.UUID | None = None,
    public_no: str = "2026-000001",
    direction: str = "service",
    status: str = "new",
) -> uuid.UUID:
    request_id = request_id or uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO requests
            (id, public_no, direction, source_id, client_id, location_id,
             status)
        VALUES
            (:id, :public_no, :direction, :source_id, :client_id,
             :location_id, :status)
        """,
        {
            "id": request_id,
            "public_no": public_no,
            "direction": direction,
            "source_id": ids["source"],
            "client_id": ids["client"],
            "location_id": ids["location"],
            "status": status,
        },
    )
    return request_id


def _insert_enduro_request_with_participants(
    url: URL,
    ids: dict[str, uuid.UUID],
    *,
    request_id: uuid.UUID,
    public_no: str,
    participant_count: int,
) -> None:
    statements: list[tuple[str, dict[str, object]]] = [
        (
            """
            INSERT INTO requests
                (id, public_no, direction, source_id, client_id, location_id,
                 status)
            VALUES
                (:id, :public_no, 'enduro', :source_id, :client_id,
                 :location_id, 'new')
            """,
            {
                "id": request_id,
                "public_no": public_no,
                "source_id": ids["source"],
                "client_id": ids["client"],
                "location_id": ids["location"],
            },
        )
    ]
    for seq in range(1, participant_count + 1):
        statements.append(
            (
                """
                INSERT INTO request_participants
                    (id, request_id, seq, bike_source, motorcycle_model_id)
                VALUES
                    (:id, :request_id, :seq, 'company', :model_id)
                """,
                {
                    "id": uuid.uuid4(),
                    "request_id": request_id,
                    "seq": seq,
                    "model_id": ids["model"],
                },
            )
        )
    _execute_many(url, statements)


def test_phase_4_tables_columns_and_defaults(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    tables = {
        row[0]
        for row in _fetchall(
            fresh_database_url,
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
        fresh_database_url,
        """
        SELECT table_name, column_name, data_type, is_nullable, column_default
        FROM information_schema.columns
        WHERE table_schema = 'public'
        """,
    )
    by_table: dict[str, dict[str, tuple]] = {}
    for row in columns:
        if row[0] in PHASE4_TABLES:
            by_table.setdefault(row[0], {})[row[1]] = row

    assert set(by_table["request_number_sequences"]) == {"year", "last_value"}
    assert by_table["request_number_sequences"]["year"][2] == "smallint"
    assert by_table["request_number_sequences"]["year"][3] == "NO"
    assert by_table["request_number_sequences"]["year"][4] is None
    assert by_table["request_number_sequences"]["last_value"][2] == "integer"
    assert by_table["request_number_sequences"]["last_value"][3] == "NO"
    assert "1" in by_table["request_number_sequences"]["last_value"][4]

    assert set(by_table["requests"]) == {
        "id",
        "public_no",
        "direction",
        "source_id",
        "client_id",
        "location_id",
        "contact_name",
        "contact_phone",
        "status",
        "total_amount",
        "admin_comment",
        "created_by_admin_id",
        "created_at",
        "updated_at",
    }
    expected_requests = {
        "id": ("uuid", "NO"),
        "public_no": ("text", "NO"),
        "direction": ("text", "NO"),
        "source_id": ("uuid", "NO"),
        "client_id": ("uuid", "NO"),
        "location_id": ("uuid", "NO"),
        "contact_name": ("text", "YES"),
        "contact_phone": ("text", "YES"),
        "status": ("text", "NO"),
        "total_amount": ("numeric", "YES"),
        "admin_comment": ("text", "YES"),
        "created_by_admin_id": ("uuid", "YES"),
        "created_at": ("timestamp with time zone", "NO"),
        "updated_at": ("timestamp with time zone", "NO"),
    }
    for name, (data_type, nullable) in expected_requests.items():
        assert by_table["requests"][name][2] == data_type
        assert by_table["requests"][name][3] == nullable

    assert set(by_table["request_drafts"]) == {
        "id",
        "client_id",
        "direction",
        "payload",
        "created_at",
        "updated_at",
        "expires_at",
        "submitted_request_id",
        "deactivated_at",
    }
    assert by_table["request_drafts"]["client_id"][3] == "YES"
    assert by_table["request_drafts"]["direction"][3] == "NO"
    assert by_table["request_drafts"]["payload"][2] == "jsonb"
    assert by_table["request_drafts"]["payload"][3] == "YES"
    assert by_table["request_drafts"]["expires_at"][2] == "timestamp with time zone"
    assert by_table["request_drafts"]["expires_at"][3] == "NO"

    assert set(by_table["enduro_details"]) == {
        "request_id",
        "format",
        "experience",
        "track_type",
        "start_at",
        "paid_hours",
    }
    assert set(by_table["service_details"]) == {"request_id", "description"}
    assert by_table["service_details"]["description"][3] == "NO"

    assert set(by_table["request_participants"]) == {
        "id",
        "request_id",
        "seq",
        "bike_source",
        "motorcycle_model_id",
        "boot_size",
        "helmet_size",
        "jersey_size",
        "pants_size",
        "glove_size",
    }
    assert by_table["request_participants"]["bike_source"][2] == "text"
    assert by_table["request_participants"]["boot_size"][2] == "text"
    assert by_table["request_participants"]["boot_size"][3] == "YES"

    assert set(by_table["request_motorcycles"]) == {
        "id",
        "request_id",
        "model_id",
        "quantity",
        "hours",
        "unit_price_snapshot",
        "weekend_applied",
        "line_total",
    }
    assert by_table["request_motorcycles"]["quantity"][2] == "integer"
    assert by_table["request_motorcycles"]["unit_price_snapshot"][2] == "numeric"
    assert by_table["request_motorcycles"]["weekend_applied"][4] is not None

    assert set(by_table["request_price_lines"]) == {
        "id",
        "request_id",
        "line_type",
        "model_id",
        "description",
        "quantity",
        "hours",
        "unit_price",
        "amount",
        "sort_order",
    }
    assert by_table["request_price_lines"]["quantity"][2] == "numeric"
    assert by_table["request_price_lines"]["quantity"][3] == "NO"
    assert by_table["request_price_lines"]["hours"][2] == "numeric"
    assert by_table["request_price_lines"]["hours"][3] == "YES"
    assert by_table["request_price_lines"]["sort_order"][4] is not None

    assert set(by_table["request_finance"]) == {
        "request_id",
        "prepayment_required",
        "prepayment_amount",
        "updated_at",
    }
    assert "total_amount" not in by_table["request_finance"]
    assert "payment_status" not in by_table["request_finance"]
    assert by_table["request_finance"]["prepayment_required"][4] is not None
    assert by_table["request_finance"]["prepayment_amount"][4] is not None
    assert by_table["request_finance"]["updated_at"][4] is not None

    assert set(by_table["request_status_history"]) == {
        "id",
        "request_id",
        "from_status",
        "to_status",
        "changed_at",
        "changed_by_admin_id",
        "comment",
    }
    assert by_table["request_status_history"]["from_status"][3] == "YES"
    assert by_table["request_status_history"]["to_status"][3] == "NO"
    assert by_table["request_status_history"]["changed_at"][2] == (
        "timestamp with time zone"
    )

    for table_name in PHASE4_TABLES:
        if "id" in by_table[table_name]:
            assert by_table[table_name]["id"][4] is None
        for column_name in ("created_at", "updated_at", "changed_at"):
            if column_name in by_table[table_name]:
                default = by_table[table_name][column_name][4]
                assert default is not None
                assert "now()" in default.lower()


def test_phase_4_constraints_indexes_triggers_and_no_seed_rows(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")

    constraints = _fetchall(
        fresh_database_url,
        """
        SELECT conrelid::regclass::text, conname, contype
        FROM pg_constraint
        WHERE connamespace = 'public'::regnamespace
          AND contype <> 't'
        """,
    )
    by_table: dict[str, dict[str, str]] = {}
    for table, name, kind in constraints:
        if table in PHASE4_TABLES:
            by_table.setdefault(table, {})[name] = _text(kind)

    expected_constraints = {
        "request_number_sequences": {
            "pk_request_number_sequences": "p",
            "ck_request_number_sequences_last_value_range": "c",
        },
        "requests": {
            "pk_requests": "p",
            "uq_requests_public_no": "u",
            "ck_requests_public_no_format": "c",
            "ck_requests_direction": "c",
            "ck_requests_status": "c",
            "ck_requests_total_amount_non_negative": "c",
            "fk_requests_source_id_sources": "f",
            "fk_requests_client_id_clients": "f",
            "fk_requests_location_id_locations": "f",
            "fk_requests_created_by_admin_id_admin_users": "f",
        },
        "request_drafts": {
            "pk_request_drafts": "p",
            "uq_request_drafts_submitted_request_id": "u",
            "ck_request_drafts_direction": "c",
            "ck_request_drafts_expires_after_created": "c",
            "fk_request_drafts_client_id_clients": "f",
            "fk_request_drafts_submitted_request_id_requests": "f",
        },
        "enduro_details": {
            "pk_enduro_details": "p",
            "ck_enduro_details_paid_hours_range": "c",
            "fk_enduro_details_request_id_requests": "f",
        },
        "service_details": {
            "pk_service_details": "p",
            "fk_service_details_request_id_requests": "f",
        },
        "request_participants": {
            "pk_request_participants": "p",
            "uq_request_participants_request_id_seq": "u",
            "ck_request_participants_bike_source": "c",
            "ck_request_participants_company_requires_model": "c",
            "fk_request_participants_request_id_requests": "f",
            "fk_request_participants_motorcycle_model_id_motorcycle_models": "f",
        },
        "request_motorcycles": {
            "pk_request_motorcycles": "p",
            "uq_request_motorcycles_request_id_model_id": "u",
            "ck_request_motorcycles_quantity_positive": "c",
            "ck_request_motorcycles_hours_positive": "c",
            "ck_request_motorcycles_unit_price_snapshot_non_negative": "c",
            "ck_request_motorcycles_line_total_non_negative": "c",
            "fk_request_motorcycles_request_id_requests": "f",
            "fk_request_motorcycles_model_id_motorcycle_models": "f",
        },
        "request_price_lines": {
            "pk_request_price_lines": "p",
            "ck_request_price_lines_quantity_positive": "c",
            "ck_request_price_lines_hours_positive": "c",
            "ck_request_price_lines_unit_price_non_negative": "c",
            "ck_request_price_lines_amount_non_negative": "c",
            "fk_request_price_lines_request_id_requests": "f",
            "fk_request_price_lines_model_id_motorcycle_models": "f",
        },
        "request_finance": {
            "pk_request_finance": "p",
            "ck_request_finance_prepayment_amount_non_negative": "c",
            "fk_request_finance_request_id_requests": "f",
        },
        "request_status_history": {
            "pk_request_status_history": "p",
            "ck_request_status_history_from_status": "c",
            "ck_request_status_history_to_status": "c",
            "fk_request_status_history_request_id_requests": "f",
            "fk_request_status_history_changed_by_admin_id_admin_users": "f",
        },
    }
    assert by_table == expected_constraints

    indexes = {
        (row[0], row[1]): _text(row[2])
        for row in _fetchall(
            fresh_database_url,
            """
            SELECT tablename, indexname, indexdef
            FROM pg_indexes
            WHERE schemaname = 'public'
            """,
        )
        if row[0] in PHASE4_TABLES
    }
    expected_index_names = {
        ("requests", "ix_requests_source_id"),
        ("requests", "ix_requests_client_id"),
        ("requests", "ix_requests_location_id"),
        ("requests", "ix_requests_created_by_admin_id"),
        ("requests", "ix_requests_status"),
        ("requests", "ix_requests_created_at"),
        ("request_drafts", "ix_request_drafts_client_id"),
        ("request_drafts", "ix_request_drafts_expires_at"),
        (
            "request_participants",
            "ix_request_participants_motorcycle_model_id",
        ),
        ("request_motorcycles", "ix_request_motorcycles_model_id"),
        ("request_price_lines", "ix_request_price_lines_request_id"),
        ("request_price_lines", "ix_request_price_lines_model_id"),
        (
            "request_status_history",
            "ix_request_status_history_request_id_changed_at",
        ),
        (
            "request_status_history",
            "ix_request_status_history_changed_by_admin_id",
        ),
    }
    assert expected_index_names.issubset(set(indexes))
    assert "UNIQUE" not in indexes[
        ("request_drafts", "ix_request_drafts_expires_at")
    ]
    assert "UNIQUE" not in indexes[("requests", "ix_requests_status")]
    assert "UNIQUE" not in indexes[("requests", "ix_requests_created_at")]

    triggers = _fetchall(
        fresh_database_url,
        """
        SELECT c.relname, t.tgname, t.tgdeferrable, t.tginitdeferred
        FROM pg_trigger t
        JOIN pg_class c ON c.oid = t.tgrelid
        WHERE NOT t.tgisinternal
        """,
    )
    trigger_names = {(row[0], row[1]): (row[2], row[3]) for row in triggers}
    assert ("requests", "trg_requests_public_no_immutable") in trigger_names
    assert (
        "request_status_history",
        "trg_request_status_history_append_only",
    ) in trigger_names
    assert (
        "request_participants",
        "trg_request_participants_lock_and_limit",
    ) in trigger_names
    assert (
        "requests",
        "trg_requests_enduro_participants_count",
    ) in trigger_names
    assert (
        "request_participants",
        "trg_request_participants_enduro_count",
    ) in trigger_names
    assert trigger_names[
        ("requests", "trg_requests_enduro_participants_count")
    ] == (True, True)
    assert trigger_names[
        ("request_participants", "trg_request_participants_enduro_count")
    ] == (True, True)

    functions = _fetchall(
        fresh_database_url,
        """
        SELECT p.proname
        FROM pg_proc p
        JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public'
        """,
    )
    function_names = {row[0] for row in functions}
    assert {
        "prevent_requests_public_no_update",
        "prevent_request_status_history_mutation",
        "request_participants_before_mutation",
        "check_request_participants_count",
    }.issubset(function_names)

    for table in PHASE4_TABLES:
        assert _scalar(fresh_database_url, f"SELECT count(*) FROM {table}") == 0


def test_requests_constraints_immutability_history_and_append_only(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_dependencies(url)
    request_id = _insert_request(url, ids, public_no="2026-000001")

    for bad_public_no in ("2026-1", "26-000001", "2026-0000001", "2026-ABCDEF"):
        exc = _expect_integrity_error(
            url,
            """
            INSERT INTO requests
                (id, public_no, direction, source_id, client_id, location_id,
                 status)
            VALUES
                (:id, :public_no, 'service', :source_id, :client_id,
                 :location_id, 'new')
            """,
            {
                "id": uuid.uuid4(),
                "public_no": bad_public_no,
                "source_id": ids["source"],
                "client_id": ids["client"],
                "location_id": ids["location"],
            },
        )
        assert "ck_requests_public_no_format" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO requests
            (id, public_no, direction, source_id, client_id, location_id,
             status)
        VALUES
            (:id, '2026-000001', 'service', :source_id, :client_id,
             :location_id, 'new')
        """,
        {
            "id": uuid.uuid4(),
            "source_id": ids["source"],
            "client_id": ids["client"],
            "location_id": ids["location"],
        },
    )
    assert "uq_requests_public_no" in str(exc)

    for column, value in (("direction", "bad"), ("status", "bad")):
        statement = f"""
            INSERT INTO requests
                (id, public_no, direction, source_id, client_id, location_id,
                 status)
            VALUES
                (:id, :public_no, :direction, :source_id, :client_id,
                 :location_id, :status)
        """
        params = {
            "id": uuid.uuid4(),
            "public_no": f"2026-00{column == 'direction' and '0002' or '0003'}",
            "direction": value if column == "direction" else "service",
            "source_id": ids["source"],
            "client_id": ids["client"],
            "location_id": ids["location"],
            "status": value if column == "status" else "new",
        }
        exc = _expect_integrity_error(url, statement, params)
        expected = (
            "ck_requests_direction"
            if column == "direction"
            else "ck_requests_status"
        )
        assert expected in str(exc)

    # Other fields remain updatable, while public_no is immutable.
    _execute(
        url,
        """
        UPDATE requests
        SET contact_name = 'Changed',
            contact_phone = '+79990000000',
            admin_comment = 'updated',
            status = 'pending_confirmation'
        WHERE id = :id
        """,
        {"id": request_id},
    )
    exc = _expect_integrity_error(
        url,
        "UPDATE requests SET public_no = '2026-999999' WHERE id = :id",
        {"id": request_id},
    )
    assert "public_no is immutable" in str(exc)

    _execute(
        url,
        """
        INSERT INTO request_status_history
            (id, request_id, from_status, to_status, changed_by_admin_id,
             comment)
        VALUES
            (:id, :request_id, NULL, 'new', :admin_id, 'created')
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "admin_id": ids["admin"],
        },
    )
    _execute(
        url,
        """
        INSERT INTO request_status_history
            (id, request_id, from_status, to_status, changed_at)
        VALUES
            (:id, :request_id, 'new', 'pending_confirmation',
             now() + interval '1 minute')
        """,
        {"id": uuid.uuid4(), "request_id": request_id},
    )
    rows = _fetchall(
        url,
        """
        SELECT from_status, to_status
        FROM request_status_history
        WHERE request_id = :request_id
        ORDER BY changed_at
        """,
        {"request_id": request_id},
    )
    assert rows == [(None, "new"), ("new", "pending_confirmation")]

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO request_status_history
            (id, request_id, from_status, to_status)
        VALUES (:id, :request_id, NULL, 'completed')
        """,
        {"id": uuid.uuid4(), "request_id": request_id},
    )
    assert "ck_request_status_history_to_status" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO request_status_history
            (id, request_id, from_status, to_status)
        VALUES (:id, :request_id, 'completed', 'new')
        """,
        {"id": uuid.uuid4(), "request_id": request_id},
    )
    assert "ck_request_status_history_from_status" in str(exc)

    exc = _expect_integrity_error(
        url,
        "UPDATE request_status_history SET comment = 'edited' WHERE request_id = :request_id",
        {"request_id": request_id},
    )
    assert "append-only" in str(exc)

    exc = _expect_integrity_error(
        url,
        "DELETE FROM request_status_history WHERE request_id = :request_id",
        {"request_id": request_id},
    )
    assert "append-only" in str(exc)


def test_request_drafts_constraints_and_payload(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_dependencies(url)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO request_drafts
            (id, direction, expires_at, created_at)
        VALUES
            (:id, 'service', '2026-01-01T00:00:00+00:00',
             '2026-01-02T00:00:00+00:00')
        """,
        {"id": uuid.uuid4()},
    )
    assert "ck_request_drafts_expires_after_created" in str(exc)

    first_draft = uuid.uuid4()
    second_draft = uuid.uuid4()
    _execute_many(
        url,
        [
            (
                """
                INSERT INTO request_drafts
                    (id, client_id, direction, payload, expires_at)
                VALUES
                    (:id, NULL, 'enduro', '{"step": 1}'::jsonb,
                     '2030-06-08T00:00:00+00:00')
                """,
                {"id": first_draft},
            ),
            (
                """
                INSERT INTO request_drafts
                    (id, client_id, direction, expires_at)
                VALUES
                    (:id, :client_id, 'service', '2030-06-08T00:00:00+00:00')
                """,
                {"id": second_draft, "client_id": ids["client"]},
            ),
        ],
    )
    rows = _fetchall(
        url,
        """
        SELECT payload, deactivated_at, submitted_request_id
        FROM request_drafts
        ORDER BY id
        """,
    )
    assert len(rows) == 2
    assert all(row[1] is None and row[2] is None for row in rows)
    assert any(row[0] == {"step": 1} for row in rows)

    request_id = _insert_request(url, ids, public_no="2026-000010")
    _execute(
        url,
        """
        UPDATE request_drafts
        SET submitted_request_id = :request_id,
            deactivated_at = now()
        WHERE id = :id
        """,
        {"id": first_draft, "request_id": request_id},
    )
    exc = _expect_integrity_error(
        url,
        "UPDATE request_drafts SET submitted_request_id = :request_id WHERE id = :id",
        {"id": second_draft, "request_id": request_id},
    )
    assert "uq_request_drafts_submitted_request_id" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO request_drafts (id, direction, expires_at)
        VALUES (:id, 'bad', '2026-06-08T00:00:00+00:00')
        """,
        {"id": uuid.uuid4()},
    )
    assert "ck_request_drafts_direction" in str(exc)


def test_enduro_service_details_and_request_finance_constraints(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_dependencies(url)

    service_id = _insert_request(
        url,
        ids,
        public_no="2026-000020",
        direction="service",
    )
    enduro_id = uuid.uuid4()
    _insert_enduro_request_with_participants(
        url,
        ids,
        request_id=enduro_id,
        public_no="2026-000021",
        participant_count=1,
    )

    _execute_many(
        url,
        [
            (
                "INSERT INTO service_details (request_id, description) "
                "VALUES (:id, 'Engine service')",
                {"id": service_id},
            ),
            (
                """
                INSERT INTO enduro_details
                    (request_id, format, experience, track_type, start_at,
                     paid_hours)
                VALUES
                    (:id, 'group', 'beginner', 'forest',
                     '2026-06-01T08:00:00+00:00', 7)
                """,
                {"id": enduro_id},
            ),
        ],
    )

    for hours in (0, 8):
        exc = _expect_integrity_error(
            url,
            """
            INSERT INTO enduro_details (request_id, paid_hours)
            VALUES (:id, :hours)
            """,
            {"id": enduro_id, "hours": hours},
        )
        assert "pk_enduro_details" in str(exc) or "ck_enduro_details_paid_hours_range" in str(exc)

    # Use a fresh request for the invalid paid_hours check itself.
    second_enduro = uuid.uuid4()
    _insert_enduro_request_with_participants(
        url,
        ids,
        request_id=second_enduro,
        public_no="2026-000022",
        participant_count=1,
    )
    for hours in (0, 8):
        exc = _expect_integrity_error(
            url,
            "INSERT INTO enduro_details (request_id, paid_hours) "
            "VALUES (:id, :hours)",
            {"id": second_enduro, "hours": hours},
        )
        assert "ck_enduro_details_paid_hours_range" in str(exc)

    exc = _expect_integrity_error(
        url,
        "INSERT INTO service_details (request_id, description) VALUES (:id, NULL)",
        {"id": second_enduro},
    )
    assert "description" in str(exc).lower()
    assert "not-null" in str(exc).lower()

    exc = _expect_integrity_error(
        url,
        "INSERT INTO service_details (request_id, description) VALUES (:id, 'x')",
        {"id": uuid.uuid4()},
    )
    assert "fk_service_details_request_id_requests" in str(exc)

    exc = _expect_integrity_error(
        url,
        "UPDATE requests SET total_amount = -1 WHERE id = :id",
        {"id": service_id},
    )
    assert "ck_requests_total_amount_non_negative" in str(exc)

    exc = _expect_integrity_error(
        url,
        "INSERT INTO request_finance (request_id, prepayment_amount) "
        "VALUES (:id, -1)",
        {"id": service_id},
    )
    assert "ck_request_finance_prepayment_amount_non_negative" in str(exc)

    # When requests.total_amount is NULL, prepayment_amount must stay zero.
    exc = _expect_integrity_error(
        url,
        "INSERT INTO request_finance (request_id, prepayment_amount) "
        "VALUES (:id, 1.00)",
        {"id": service_id},
    )
    assert "prepayment_amount must be 0 when total_amount is NULL" in str(exc)

    _execute(
        url,
        "UPDATE requests SET total_amount = 1000.00 WHERE id = :id",
        {"id": service_id},
    )
    _execute(
        url,
        """
        INSERT INTO request_finance
            (request_id, prepayment_required, prepayment_amount)
        VALUES (:id, true, 300.00)
        """,
        {"id": service_id},
    )
    finance_row = _fetchall(
        url,
        """
        SELECT prepayment_required, prepayment_amount, updated_at IS NOT NULL
        FROM request_finance
        WHERE request_id = :id
        """,
        {"id": service_id},
    )[0]
    assert finance_row == (True, 300.0, True) or (
        finance_row[0] is True
        and str(finance_row[1]) == "300.00"
        and finance_row[2] is True
    )

    exc = _expect_integrity_error(
        url,
        "UPDATE request_finance SET prepayment_amount = 1000.01 "
        "WHERE request_id = :id",
        {"id": service_id},
    )
    assert "prepayment_amount cannot exceed requests.total_amount" in str(exc)

    exc = _expect_integrity_error(
        url,
        "UPDATE requests SET total_amount = 250.00 WHERE id = :id",
        {"id": service_id},
    )
    assert "prepayment_amount cannot exceed requests.total_amount" in str(exc)

    exc = _expect_integrity_error(
        url,
        "UPDATE requests SET total_amount = NULL WHERE id = :id",
        {"id": service_id},
    )
    assert "prepayment_amount must be 0 when total_amount is NULL" in str(exc)

    # Reducing total_amount requires reducing prepayment_amount first.
    _execute(
        url,
        "UPDATE request_finance SET prepayment_amount = 250.00 "
        "WHERE request_id = :id",
        {"id": service_id},
    )
    _execute(
        url,
        "UPDATE requests SET total_amount = 250.00 WHERE id = :id",
        {"id": service_id},
    )

    second_request = _insert_request(
        url,
        ids,
        public_no="2026-000023",
        direction="service",
    )
    exc = _expect_integrity_error(
        url,
        "INSERT INTO request_finance (request_id, prepayment_amount) "
        "VALUES (:id, 1000.01)",
        {"id": second_request},
    )
    assert "prepayment_amount must be 0 when total_amount is NULL" in str(exc)


def test_request_participants_bike_source_and_unique_seq(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_dependencies(url)
    request_id = _insert_request(
        url,
        ids,
        public_no="2026-000030",
        direction="service",
    )

    _execute(
        url,
        """
        INSERT INTO request_participants
            (id, request_id, seq, bike_source, motorcycle_model_id)
        VALUES (:id, :request_id, 1, 'own', NULL)
        """,
        {"id": uuid.uuid4(), "request_id": request_id},
    )
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO request_participants
            (id, request_id, seq, bike_source, motorcycle_model_id)
        VALUES (:id, :request_id, 2, 'company', NULL)
        """,
        {"id": uuid.uuid4(), "request_id": request_id},
    )
    assert "ck_request_participants_company_requires_model" in str(exc)

    _execute(
        url,
        """
        INSERT INTO request_participants
            (id, request_id, seq, bike_source, motorcycle_model_id,
             boot_size, helmet_size, jersey_size, pants_size, glove_size)
        VALUES (:id, :request_id, 2, 'company', :model_id,
                '42', 'M', 'L', 'M', 'XL')
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "model_id": ids["model"],
        },
    )
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO request_participants
            (id, request_id, seq, bike_source, motorcycle_model_id)
        VALUES (:id, :request_id, 1, 'own', NULL)
        """,
        {"id": uuid.uuid4(), "request_id": request_id},
    )
    assert "uq_request_participants_request_id_seq" in str(exc)

    exc = _expect_integrity_error(
        url,
        "UPDATE request_participants SET bike_source = 'bad' "
        "WHERE request_id = :request_id AND seq = 1",
        {"request_id": request_id},
    )
    assert "ck_request_participants_bike_source" in str(exc)


def test_request_motorcycles_and_price_lines_constraints(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_dependencies(url)
    request_id = _insert_request(
        url,
        ids,
        public_no="2026-000040",
        direction="service",
    )

    _execute(
        url,
        """
        INSERT INTO request_motorcycles
            (id, request_id, model_id, quantity, hours,
             unit_price_snapshot, line_total)
        VALUES (:id, :request_id, :model_id, 2, 3, 2000.00, 12000.00)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "model_id": ids["model"],
        },
    )
    row = _fetchall(
        url,
        """
        SELECT quantity, hours, unit_price_snapshot, weekend_applied, line_total
        FROM request_motorcycles
        WHERE request_id = :request_id
        """,
        {"request_id": request_id},
    )[0]
    assert row[0] == 2 and row[1] == 3 and row[3] is False
    assert str(row[2]) == "2000.00" and str(row[4]) == "12000.00"

    for column, value, expected_constraint in (
        ("quantity", 0, "ck_request_motorcycles_quantity_positive"),
        ("hours", 0, "ck_request_motorcycles_hours_positive"),
        (
            "unit_price_snapshot",
            -1,
            "ck_request_motorcycles_unit_price_snapshot_non_negative",
        ),
        ("line_total", -1, "ck_request_motorcycles_line_total_non_negative"),
    ):
        exc = _expect_integrity_error(
            url,
            f"""
            INSERT INTO request_motorcycles
                (id, request_id, model_id, quantity, hours,
                 unit_price_snapshot, line_total)
            VALUES (:id, :request_id, :model_id, :quantity, :hours,
                    :unit_price, :line_total)
            """,
            {
                "id": uuid.uuid4(),
                "request_id": request_id,
                "model_id": ids["model"],
                "quantity": value if column == "quantity" else 1,
                "hours": value if column == "hours" else 1,
                "unit_price": value if column == "unit_price_snapshot" else 0,
                "line_total": value if column == "line_total" else 0,
            },
        )
        assert expected_constraint in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO request_motorcycles
            (id, request_id, model_id, quantity, hours,
             unit_price_snapshot, line_total)
        VALUES (:id, :request_id, :model_id, 1, 1, 0, 0)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "model_id": ids["model"],
        },
    )
    assert "uq_request_motorcycles_request_id_model_id" in str(exc)

    _execute(
        url,
        """
        INSERT INTO request_price_lines
            (id, request_id, line_type, model_id, description,
             quantity, hours, unit_price, amount)
        VALUES
            (:id, :request_id, 'custom_rental', :model_id, 'Fractional',
             1.50, 2.25, 1000.00, 3375.00)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "model_id": ids["model"],
        },
    )
    price_rows = _fetchall(
        url,
        """
        SELECT quantity, hours, unit_price, amount, sort_order
        FROM request_price_lines
        WHERE request_id = :request_id
        """,
        {"request_id": request_id},
    )
    assert len(price_rows) == 1
    assert str(price_rows[0][0]) == "1.50"
    assert str(price_rows[0][1]) == "2.25"
    assert str(price_rows[0][2]) == "1000.00"
    assert str(price_rows[0][3]) == "3375.00"
    assert price_rows[0][4] == 0

    _execute(
        url,
        """
        INSERT INTO request_price_lines
            (id, request_id, line_type, quantity, hours, unit_price, amount)
        VALUES (:id, :request_id, 'guide', 1.00, NULL, 1000.00, 1000.00)
        """,
        {"id": uuid.uuid4(), "request_id": request_id},
    )

    for params_override, expected_constraint in (
        ({"quantity": 0}, "ck_request_price_lines_quantity_positive"),
        ({"hours": 0}, "ck_request_price_lines_hours_positive"),
        ({"unit_price": -1}, "ck_request_price_lines_unit_price_non_negative"),
        ({"amount": -1}, "ck_request_price_lines_amount_non_negative"),
    ):
        exc = _expect_integrity_error(
            url,
            """
            INSERT INTO request_price_lines
                (id, request_id, line_type, quantity, hours,
                 unit_price, amount)
            VALUES
                (:id, :request_id, 'x', :quantity, :hours, :unit_price, :amount)
            """,
            {
                "id": uuid.uuid4(),
                "request_id": request_id,
                "quantity": params_override.get("quantity", 1),
                "hours": params_override.get("hours", 1),
                "unit_price": params_override.get("unit_price", 0),
                "amount": params_override.get("amount", 0),
            },
        )
        assert expected_constraint in str(exc)


def test_numbering_allocation_year_reset_and_exhaustion(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    async def allocate(moment: datetime) -> str:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                return await allocate_request_number(connection, moment=moment)
        finally:
            await engine.dispose()

    first = asyncio.run(allocate(datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)))
    second = asyncio.run(allocate(datetime(2026, 6, 1, 11, 0, tzinfo=timezone.utc)))
    new_year = asyncio.run(
        allocate(datetime(2026, 12, 31, 21, 0, tzinfo=timezone.utc))
    )
    assert first == "2026-000001"
    assert second == "2026-000002"
    assert new_year == "2027-000001"

    _execute(
        url,
        """
        INSERT INTO request_number_sequences (year, last_value)
        VALUES (2028, 999999)
        """,
    )
    with pytest.raises(RequestNumberExhausted):
        asyncio.run(allocate(datetime(2028, 6, 1, tzinfo=timezone.utc)))
    with pytest.raises(RequestNumberExhausted):
        asyncio.run(allocate(datetime(2028, 6, 1, tzinfo=timezone.utc)))
    assert _scalar(
        url,
        "SELECT last_value FROM request_number_sequences WHERE year = 2028",
    ) == 999999
    assert asyncio.run(
        allocate(datetime(2029, 1, 1, tzinfo=timezone.utc))
    ) == "2029-000001"


def test_numbering_concurrent_allocation_has_no_duplicates(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    moment = datetime(2030, 6, 1, tzinfo=timezone.utc)

    async def allocate_one() -> str:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                return await allocate_request_number(connection, moment=moment)
        finally:
            await engine.dispose()

    async def run_all() -> list[str]:
        return list(
            await asyncio.gather(*(allocate_one() for _ in range(20)))
        )

    numbers = asyncio.run(run_all())
    assert len(numbers) == 20
    assert len(set(numbers)) == 20
    assert sorted(numbers) == [f"2030-{i:06d}" for i in range(1, 21)]


def test_enduro_participant_limits_and_service_not_limited(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_dependencies(url)

    # 0 participants for an enduro request fails on COMMIT.
    zero_request = uuid.uuid4()
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO requests
            (id, public_no, direction, source_id, client_id, location_id,
             status)
        VALUES
            (:id, '2026-000050', 'enduro', :source_id, :client_id,
             :location_id, 'new')
        """,
        {
            "id": zero_request,
            "source_id": ids["source"],
            "client_id": ids["client"],
            "location_id": ids["location"],
        },
    )
    assert "between 1 and 10 participants" in str(exc).lower()

    # Request and participants created in one transaction succeed.
    one_request = uuid.uuid4()
    _insert_enduro_request_with_participants(
        url,
        ids,
        request_id=one_request,
        public_no="2026-000051",
        participant_count=1,
    )
    ten_request = uuid.uuid4()
    _insert_enduro_request_with_participants(
        url,
        ids,
        request_id=ten_request,
        public_no="2026-000052",
        participant_count=10,
    )
    assert _scalar(
        url,
        "SELECT count(*) FROM request_participants WHERE request_id = :id",
        {"id": ten_request},
    ) == 10

    # 11th participant is rejected immediately.
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO request_participants
            (id, request_id, seq, bike_source, motorcycle_model_id)
        VALUES (:id, :request_id, 11, 'company', :model_id)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": ten_request,
            "model_id": ids["model"],
        },
    )
    assert "more than 10 participants" in str(exc).lower()

    # Creating request + 11 participants in one transaction fails.
    eleven_request = uuid.uuid4()
    statements: list[tuple[str, dict[str, object]]] = [
        (
            """
            INSERT INTO requests
                (id, public_no, direction, source_id, client_id, location_id,
                 status)
            VALUES
                (:id, '2026-000053', 'enduro', :source_id, :client_id,
                 :location_id, 'new')
            """,
            {
                "id": eleven_request,
                "source_id": ids["source"],
                "client_id": ids["client"],
                "location_id": ids["location"],
            },
        )
    ]
    for seq in range(1, 12):
        statements.append(
            (
                """
                INSERT INTO request_participants
                    (id, request_id, seq, bike_source, motorcycle_model_id)
                VALUES (:id, :request_id, :seq, 'company', :model_id)
                """,
                {
                    "id": uuid.uuid4(),
                    "request_id": eleven_request,
                    "seq": seq,
                    "model_id": ids["model"],
                },
            )
        )
    exc = _expect_integrity_error_many(url, statements)
    assert "more than 10 participants" in str(exc).lower()
    assert _scalar(
        url,
        "SELECT count(*) FROM requests WHERE id = :id",
        {"id": eleven_request},
    ) == 0

    # Deleting the last participant of an enduro request fails at COMMIT.
    exc = _expect_integrity_error(
        url,
        "DELETE FROM request_participants WHERE request_id = :id",
        {"id": one_request},
    )
    assert "between 1 and 10 participants" in str(exc).lower()
    assert _scalar(
        url,
        "SELECT count(*) FROM request_participants WHERE request_id = :id",
        {"id": one_request},
    ) == 1

    # Service requests have no 1..10 participant restriction.
    service_zero = _insert_request(
        url,
        ids,
        public_no="2026-000054",
        direction="service",
    )
    assert _scalar(
        url,
        "SELECT count(*) FROM request_participants WHERE request_id = :id",
        {"id": service_zero},
    ) == 0
    _execute_many(
        url,
        [
            (
                """
                INSERT INTO request_participants
                    (id, request_id, seq, bike_source, motorcycle_model_id)
                VALUES (:id, :request_id, :seq, 'own', NULL)
                """,
                {
                    "id": uuid.uuid4(),
                    "request_id": service_zero,
                    "seq": seq,
                },
            )
            for seq in range(1, 12)
        ],
    )
    assert _scalar(
        url,
        "SELECT count(*) FROM request_participants WHERE request_id = :id",
        {"id": service_zero},
    ) == 11


def test_concurrent_participant_inserts_respect_maximum(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_dependencies(url)
    request_id = uuid.uuid4()
    _insert_enduro_request_with_participants(
        url,
        ids,
        request_id=request_id,
        public_no="2026-000060",
        participant_count=9,
    )

    async def try_insert(seq: int) -> bool:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            try:
                async with engine.begin() as connection:
                    await connection.execute(
                        text(
                            """
                            INSERT INTO request_participants
                                (id, request_id, seq, bike_source,
                                 motorcycle_model_id)
                            VALUES (:id, :request_id, :seq, 'company',
                                    :model_id)
                            """
                        ),
                        {
                            "id": uuid.uuid4(),
                            "request_id": request_id,
                            "seq": seq,
                            "model_id": ids["model"],
                        },
                    )
            except IntegrityError:
                return False
            return True
        finally:
            await engine.dispose()

    async def run_all() -> list[bool]:
        return list(await asyncio.gather(*(try_insert(seq) for seq in range(10, 15))))

    results = asyncio.run(run_all())
    assert results.count(True) == 1
    assert results.count(False) == 4
    assert _scalar(
        url,
        "SELECT count(*) FROM request_participants WHERE request_id = :id",
        {"id": request_id},
    ) == 10


def test_concurrent_participant_moves_lock_both_requests_without_deadlock(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_dependencies(url)
    request_a = uuid.uuid4()
    request_b = uuid.uuid4()
    _insert_enduro_request_with_participants(
        url,
        ids,
        request_id=request_a,
        public_no="2026-000061",
        participant_count=2,
    )
    _insert_enduro_request_with_participants(
        url,
        ids,
        request_id=request_b,
        public_no="2026-000062",
        participant_count=2,
    )

    async def move(source: uuid.UUID, target: uuid.UUID, seq: int) -> bool:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            try:
                async with engine.begin() as connection:
                    await connection.execute(
                        text(
                            """
                            UPDATE request_participants
                            SET request_id = :target, seq = :seq
                            WHERE request_id = :source AND seq = 1
                            """
                        ),
                        {"source": source, "target": target, "seq": seq},
                    )
            except IntegrityError:
                return False
            return True
        finally:
            await engine.dispose()

    async def run_moves() -> list[bool]:
        return list(
            await asyncio.gather(
                move(request_a, request_b, 3),
                move(request_b, request_a, 3),
            )
        )

    results = asyncio.run(run_moves())
    assert results == [True, True]
    for request_id in (request_a, request_b):
        assert _scalar(
            url,
            "SELECT count(*) FROM request_participants WHERE request_id = :id",
            {"id": request_id},
        ) == 2


def test_downgrade_0004_to_0003_and_reupgrade(
    fresh_database_url: URL,
    migrations_dir: str,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0004")
    url = fresh_database_url
    ids = _seed_request_dependencies(url)

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0004"
    for table in PHASE4_TABLES:
        assert _scalar(url, f"SELECT to_regclass('public.{table}')") is not None

    downgrade_database(url, "0003")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0003"
    for table in PHASE4_TABLES:
        assert _scalar(url, f"SELECT to_regclass('public.{table}')") is None
    for function in (
        "prevent_requests_public_no_update",
        "prevent_request_status_history_mutation",
        "request_participants_before_mutation",
        "check_request_participants_count",
    ):
        assert (
            _scalar(
                url,
                "SELECT to_regprocedure(:signature)",
                {"signature": f"public.{function}()"},
            )
            is None
        )
    assert _scalar(
        url,
        "SELECT count(*) FROM clients WHERE id = :id",
        {"id": ids["client"]},
    ) == 1
    assert _scalar(
        url,
        "SELECT count(*) FROM admin_users WHERE id = :id",
        {"id": ids["admin"]},
    ) == 1
    assert _scalar(
        url,
        "SELECT count(*) FROM pg_extension WHERE extname = 'btree_gist'",
    ) == 1

    upgrade_database(url, "0004")
    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0004"
    for table in PHASE4_TABLES:
        assert _scalar(url, f"SELECT to_regclass('public.{table}')") is not None
    for table in PHASE4_TABLES:
        assert _scalar(url, f"SELECT count(*) FROM {table}") == 0
