"""Integration tests for D-088 Phase 6 Stage 2 receipts, history and VIEW."""

from __future__ import annotations

import asyncio
from itertools import count
import uuid

import pytest
from alembic.util.exc import CommandError
from sqlalchemy import select, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.db.models import RequestPaymentSummary

pytestmark = pytest.mark.integration

ALL_TABLES = {
    "locations",
    "sources",
    "motorcycle_models",
    "motorcycle_model_images",
    "motorcycle_units",
    "clients",
    "admin_users",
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
    "bookings",
    "calendar_entries",
    "motorcycle_reservations",
    "booking_status_history",
    "request_finance_history",
    "payments",
    "payment_history",
    "payment_refunds",
    "payment_refund_history",
    "receipts",
    "receipt_group_history",
}

STAGE2_FUNCTIONS = {
    "enforce_receipts_mutation",
    "check_receipt_group_consistency",
    "enforce_receipt_group_history_insert",
    "validate_receipt_group_history",
}

STAGE2_TRIGGERS = {
    ("receipts", "trg_receipts_mutation"),
    ("receipts", "trg_receipts_delete_guard"),
    ("receipts", "trg_receipts_truncate_guard"),
    ("receipts", "trg_receipts_binding_consistency"),
    ("receipt_group_history", "trg_receipt_group_history_validate_insert"),
    ("receipt_group_history", "trg_receipt_group_history_binding_consistency"),
    ("receipt_group_history", "trg_receipt_group_history_append_only"),
    ("receipt_group_history", "trg_receipt_group_history_truncate_guard"),
}

_RECEIPT_COUNTER = count(1)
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


def _exception_chain_text(exc: BaseException) -> str:
    parts: list[str] = []
    seen: set[int] = set()
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        parts.append(f"{type(current).__name__}: {current}")
        current = current.__cause__ or current.__context__
    return "\n".join(parts)


def _seed_dependencies(url: URL) -> dict[str, uuid.UUID]:
    ids = {
        "location": uuid.uuid4(),
        "source": uuid.uuid4(),
        "client": uuid.uuid4(),
        "admin": uuid.uuid4(),
        "admin2": uuid.uuid4(),
    }
    _execute_many(
        url,
        [
            (
                """
                INSERT INTO locations
                    (id, code, name, address_line, timezone)
                VALUES (:id, 'stage2_location', 'Stage 2 location', 'Address',
                        'Europe/Moscow')
                """,
                {"id": ids["location"]},
            ),
            (
                """
                INSERT INTO sources (id, code, title)
                VALUES (:id, 'stage2_source', 'Stage 2 source')
                """,
                {"id": ids["source"]},
            ),
            (
                "INSERT INTO clients (id, first_name) "
                "VALUES (:id, 'Stage 2 Client')",
                {"id": ids["client"]},
            ),
            (
                """
                INSERT INTO admin_users (id, login, password_hash, role)
                VALUES (:id, 'stage2_admin', 'hash', 'admin')
                """,
                {"id": ids["admin"]},
            ),
            (
                """
                INSERT INTO admin_users (id, login, password_hash, role)
                VALUES (:id, 'stage2_owner', 'hash', 'owner')
                """,
                {"id": ids["admin2"]},
            ),
        ],
    )
    return ids


def _insert_request(
    url: URL,
    ids: dict[str, uuid.UUID],
    *,
    request_id: uuid.UUID | None = None,
    public_no: str | None = None,
    total_amount: str | None = None,
) -> uuid.UUID:
    request_id = request_id or uuid.uuid4()
    public_no = public_no or f"2026-{next(_REQUEST_COUNTER):06d}"
    _execute(
        url,
        """
        INSERT INTO requests
            (id, public_no, direction, source_id, client_id, location_id,
             status, total_amount)
        VALUES
            (:id, :public_no, 'service', :source_id, :client_id,
             :location_id, 'new',
             CAST(CAST(:total_amount AS text) AS numeric(12, 2)))
        """,
        {
            "id": request_id,
            "public_no": public_no,
            "source_id": ids["source"],
            "client_id": ids["client"],
            "location_id": ids["location"],
            "total_amount": total_amount,
        },
    )
    return request_id


def _insert_payment(
    url: URL,
    ids: dict[str, uuid.UUID],
    request_id: uuid.UUID,
    *,
    amount: str = "100.00",
) -> uuid.UUID:
    payment_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO payments
            (id, request_id, amount, status, created_by_type,
             created_by_admin_id)
        VALUES
            (:id, :request_id,
             CAST(CAST(:amount AS text) AS numeric(12, 2)),
             'awaiting_verification', 'admin', :admin_id)
        """,
        {
            "id": payment_id,
            "request_id": request_id,
            "amount": amount,
            "admin_id": ids["admin"],
        },
    )
    return payment_id


def _confirm_payment(
    url: URL,
    ids: dict[str, uuid.UUID],
    payment_id: uuid.UUID,
) -> None:
    _execute(
        url,
        """
        UPDATE payments
        SET status = 'confirmed',
            confirmed_by_admin_id = :admin_id,
            confirmed_at = now()
        WHERE id = :id
        """,
        {"id": payment_id, "admin_id": ids["admin"]},
    )


def _void_payment(
    url: URL,
    ids: dict[str, uuid.UUID],
    payment_id: uuid.UUID,
    *,
    reason: str = "voided for test",
) -> None:
    _execute(
        url,
        """
        UPDATE payments
        SET status = 'voided',
            voided_by_admin_id = :admin_id,
            voided_at = now(),
            void_reason = :reason
        WHERE id = :id
        """,
        {"id": payment_id, "admin_id": ids["admin"], "reason": reason},
    )


def _insert_refund(
    url: URL,
    ids: dict[str, uuid.UUID],
    payment_id: uuid.UUID,
    *,
    amount: str = "10.00",
) -> uuid.UUID:
    refund_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO payment_refunds
            (id, payment_id, amount, status, created_by_admin_id)
        VALUES
            (:id, :payment_id,
             CAST(CAST(:amount AS text) AS numeric(12, 2)),
             'pending', :admin_id)
        """,
        {
            "id": refund_id,
            "payment_id": payment_id,
            "amount": amount,
            "admin_id": ids["admin"],
        },
    )
    return refund_id


def _complete_refund(url: URL, ids: dict[str, uuid.UUID], refund_id: uuid.UUID) -> None:
    _execute(
        url,
        """
        UPDATE payment_refunds
        SET status = 'completed',
            completed_by_admin_id = :admin_id,
            completed_at = now()
        WHERE id = :id
        """,
        {"id": refund_id, "admin_id": ids["admin"]},
    )


def _cancel_refund(
    url: URL,
    ids: dict[str, uuid.UUID],
    refund_id: uuid.UUID,
    *,
    reason: str = "cancelled for test",
) -> None:
    _execute(
        url,
        """
        UPDATE payment_refunds
        SET status = 'cancelled',
            cancelled_by_admin_id = :admin_id,
            cancelled_at = now(),
            cancel_reason = :reason
        WHERE id = :id
        """,
        {"id": refund_id, "admin_id": ids["admin"], "reason": reason},
    )


def _insert_receipt(
    url: URL,
    ids: dict[str, uuid.UUID],
    request_id: uuid.UUID,
    group_id: uuid.UUID,
    *,
    version_no: int = 1,
    payment_id: uuid.UUID | None = None,
    is_current: bool = True,
    replaced_at: str | None = None,
    storage_key: str | None = None,
    upload_source: str = "test_upload",
    uploaded_by_type: str = "admin",
    uploaded_by_client_id: uuid.UUID | None = None,
    uploaded_by_admin_id: uuid.UUID | None = None,
) -> uuid.UUID:
    receipt_id = uuid.uuid4()
    storage_key = storage_key or f"receipts/{receipt_id}.webp"
    if uploaded_by_type == "client":
        uploaded_by_client_id = uploaded_by_client_id or ids["client"]
        uploaded_by_admin_id = None
    elif uploaded_by_type == "admin":
        uploaded_by_admin_id = uploaded_by_admin_id or ids["admin"]
        uploaded_by_client_id = None

    _execute(
        url,
        """
        INSERT INTO receipts
            (id, request_id, payment_id, receipt_group_id, version_no,
             is_current, replaced_at, storage_key, original_filename,
             mime_type, size_bytes, upload_source, uploaded_by_type,
             uploaded_by_client_id, uploaded_by_admin_id)
        VALUES
            (:id, :request_id, :payment_id, :receipt_group_id, :version_no,
             :is_current, CAST(:replaced_at AS timestamptz), :storage_key,
             NULL, NULL, NULL, :upload_source, :uploaded_by_type,
             CAST(:uploaded_by_client_id AS uuid),
             CAST(:uploaded_by_admin_id AS uuid))
        """,
        {
            "id": receipt_id,
            "request_id": request_id,
            "payment_id": payment_id,
            "receipt_group_id": group_id,
            "version_no": version_no,
            "is_current": is_current,
            "replaced_at": replaced_at,
            "storage_key": storage_key,
            "upload_source": upload_source,
            "uploaded_by_type": uploaded_by_type,
            "uploaded_by_client_id": uploaded_by_client_id,
            "uploaded_by_admin_id": uploaded_by_admin_id,
        },
    )
    return receipt_id


def _insert_history(
    url: URL,
    group_id: uuid.UUID,
    request_id: uuid.UUID,
    old_payment_id: uuid.UUID | None,
    new_payment_id: uuid.UUID,
) -> uuid.UUID:
    history_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO receipt_group_history
            (id, receipt_group_id, request_id, old_payment_id, new_payment_id)
        VALUES (:id, :group_id, :request_id, :old_payment_id, :new_payment_id)
        """,
        {
            "id": history_id,
            "group_id": group_id,
            "request_id": request_id,
            "old_payment_id": old_payment_id,
            "new_payment_id": new_payment_id,
        },
    )
    return history_id


def _bind_group_statements(
    group_id: uuid.UUID,
    request_id: uuid.UUID,
    payment_id: uuid.UUID,
) -> list[tuple[str, dict[str, object]]]:
    return [
        (
            """
            UPDATE receipts
            SET payment_id = :payment_id
            WHERE receipt_group_id = :group_id
              AND payment_id IS NULL
            """,
            {"group_id": group_id, "payment_id": payment_id},
        ),
        (
            """
            INSERT INTO receipt_group_history
                (id, receipt_group_id, request_id, old_payment_id,
                 new_payment_id)
            VALUES (:id, :group_id, :request_id, NULL, :payment_id)
            """,
            {
                "id": uuid.uuid4(),
                "group_id": group_id,
                "request_id": request_id,
                "payment_id": payment_id,
            },
        ),
    ]


def test_upgrade_0006_to_0007_preserves_data_and_creates_exact_schema(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0006")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids, total_amount="100.00")
    _execute(
        url,
        """
        INSERT INTO request_finance
            (request_id, prepayment_required, prepayment_amount)
        VALUES (:id, false, 0.00)
        """,
        {"id": request_id},
    )
    payment_id = _insert_payment(url, ids, request_id, amount="50.00")
    _confirm_payment(url, ids, payment_id)
    refund_id = _insert_refund(url, ids, payment_id, amount="10.00")

    upgrade_database(url, "0007")
    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0007"

    tables = {
        row[0]
        for row in _fetchall(
            url,
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'",
        )
    }
    assert tables == ALL_TABLES | {"alembic_version"}
    assert "receipt_groups" not in tables
    assert "request_payment_summary" not in tables
    assert (
        _scalar(url, "SELECT to_regclass('public.request_payment_summary')")
        is not None
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM payments WHERE id = :id "
            "AND status = 'confirmed'",
            {"id": payment_id},
        )
        == 1
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM payment_refunds WHERE id = :id "
            "AND status = 'pending'",
            {"id": refund_id},
        )
        == 1
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM requests WHERE id = :id "
            "AND total_amount = 100.00",
            {"id": request_id},
        )
        == 1
    )

    expected_columns = {
        "receipts": [
            "id",
            "request_id",
            "payment_id",
            "receipt_group_id",
            "version_no",
            "is_current",
            "replaced_at",
            "storage_key",
            "original_filename",
            "mime_type",
            "size_bytes",
            "upload_source",
            "uploaded_by_type",
            "uploaded_by_client_id",
            "uploaded_by_admin_id",
            "uploaded_at",
        ],
        "receipt_group_history": [
            "id",
            "receipt_group_id",
            "request_id",
            "old_payment_id",
            "new_payment_id",
            "changed_at",
        ],
    }
    for table_name, expected in expected_columns.items():
        rows = _fetchall(
            url,
            """
            SELECT column_name, data_type, udt_name, is_nullable,
                   column_default
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = :table
            ORDER BY ordinal_position
            """,
            {"table": table_name},
        )
        assert [row[0] for row in rows] == expected

    receipt_columns = {
        row[0]: row[1:]
        for row in _fetchall(
            url,
            """
            SELECT column_name, data_type, udt_name, is_nullable,
                   column_default
            FROM information_schema.columns
            WHERE table_schema = 'public' AND table_name = 'receipts'
            """,
        )
    }
    assert receipt_columns["id"] == ("uuid", "uuid", "NO", None)
    assert receipt_columns["request_id"] == ("uuid", "uuid", "NO", None)
    assert receipt_columns["payment_id"] == ("uuid", "uuid", "YES", None)
    assert receipt_columns["receipt_group_id"] == ("uuid", "uuid", "NO", None)
    assert receipt_columns["version_no"] == (
        "integer",
        "int4",
        "NO",
        None,
    )
    assert receipt_columns["is_current"][0:3] == (
        "boolean",
        "bool",
        "NO",
    )
    assert "true" in str(receipt_columns["is_current"][3]).lower()
    assert receipt_columns["replaced_at"] == (
        "timestamp with time zone",
        "timestamptz",
        "YES",
        None,
    )
    assert receipt_columns["storage_key"][0:3] == ("text", "text", "NO")
    assert receipt_columns["size_bytes"] == ("bigint", "int8", "YES", None)
    assert receipt_columns["upload_source"][0:3] == ("text", "text", "NO")
    assert receipt_columns["uploaded_by_type"][0:3] == ("text", "text", "NO")
    assert receipt_columns["uploaded_at"][0:3] == (
        "timestamp with time zone",
        "timestamptz",
        "NO",
    )
    assert "now()" in str(receipt_columns["uploaded_at"][3]).lower()

    history_columns = {
        row[0]: row[1:]
        for row in _fetchall(
            url,
            """
            SELECT column_name, data_type, udt_name, is_nullable,
                   column_default
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'receipt_group_history'
            """,
        )
    }
    assert history_columns["old_payment_id"] == (
        "uuid",
        "uuid",
        "YES",
        None,
    )
    assert history_columns["new_payment_id"] == (
        "uuid",
        "uuid",
        "NO",
        None,
    )
    assert history_columns["changed_at"][0:3] == (
        "timestamp with time zone",
        "timestamptz",
        "NO",
    )
    assert "now()" in str(history_columns["changed_at"][3]).lower()

    constraints = {
        (row[0], row[1])
        for row in _fetchall(
            url,
            """
            SELECT c.relname, con.conname
            FROM pg_constraint con
            JOIN pg_class c ON c.oid = con.conrelid
            WHERE c.relname IN ('receipts', 'receipt_group_history')
              AND con.contype <> 't'
            """,
        )
    }
    assert constraints == {
        ("receipts", "pk_receipts"),
        ("receipts", "ck_receipts_version_no_positive"),
        ("receipts", "ck_receipts_uploaded_by_type"),
        ("receipts", "ck_receipts_uploaded_by_links"),
        ("receipts", "uq_receipts_storage_key"),
        ("receipts", "uq_receipts_receipt_group_id_version_no"),
        ("receipts", "fk_receipts_request_id_requests"),
        ("receipts", "fk_receipts_payment_id_payments"),
        ("receipts", "fk_receipts_uploaded_by_client_id_clients"),
        ("receipts", "fk_receipts_uploaded_by_admin_id_admin_users"),
        ("receipt_group_history", "pk_receipt_group_history"),
        ("receipt_group_history", "ck_receipt_group_history_payment_diff"),
        ("receipt_group_history", "fk_receipt_group_history_request_id_requests"),
        (
            "receipt_group_history",
            "fk_receipt_group_history_old_payment_id_payments",
        ),
        (
            "receipt_group_history",
            "fk_receipt_group_history_new_payment_id_payments",
        ),
    }

    receipt_indexes = {
        row[0]: row[1]
        for row in _fetchall(
            url,
            "SELECT indexname, indexdef FROM pg_indexes "
            "WHERE schemaname = 'public' AND tablename = 'receipts'",
        )
    }
    assert set(receipt_indexes) == {
        "pk_receipts",
        "uq_receipts_storage_key",
        "uq_receipts_receipt_group_id_version_no",
        "ix_receipts_request_id",
        "ix_receipts_payment_id",
        "ix_receipts_receipt_group_id",
        "uq_receipts_current_per_group",
    }
    assert "uq_receipts_current_per_payment" not in receipt_indexes
    assert "UNIQUE" in receipt_indexes["uq_receipts_current_per_group"]
    assert "WHERE is_current" in receipt_indexes["uq_receipts_current_per_group"]

    history_indexes = {
        row[0]: row[1]
        for row in _fetchall(
            url,
            "SELECT indexname, indexdef FROM pg_indexes "
            "WHERE schemaname = 'public' AND tablename = 'receipt_group_history'",
        )
    }
    assert set(history_indexes) == {
        "pk_receipt_group_history",
        "ix_receipt_group_history_receipt_group_id_changed_at",
    }
    assert "(receipt_group_id, changed_at)" in history_indexes[
        "ix_receipt_group_history_receipt_group_id_changed_at"
    ]

    triggers = {
        (row[0], row[1]): (row[2], row[3])
        for row in _fetchall(
            url,
            """
            SELECT c.relname, t.tgname, t.tgdeferrable, t.tginitdeferred
            FROM pg_trigger t
            JOIN pg_class c ON c.oid = t.tgrelid
            WHERE NOT t.tgisinternal
              AND c.relname IN ('receipts', 'receipt_group_history')
            """,
        )
    }
    assert set(triggers) == STAGE2_TRIGGERS
    assert triggers[("receipts", "trg_receipts_binding_consistency")] == (
        True,
        True,
    )
    assert triggers[
        ("receipt_group_history", "trg_receipt_group_history_binding_consistency")
    ] == (True, True)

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
    assert STAGE2_FUNCTIONS <= functions
    assert {
        "prevent_financial_history_mutation",
        "prevent_financial_delete",
        "prevent_financial_truncate",
    } <= functions

    view_columns = _fetchall(
        url,
        """
        SELECT column_name, data_type, udt_name, numeric_precision,
               numeric_scale
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'request_payment_summary'
        ORDER BY ordinal_position
        """,
    )
    assert [row[0] for row in view_columns] == [
        "request_id",
        "total_amount",
        "confirmed_amount",
        "awaiting_amount",
        "voided_amount",
        "completed_refund_amount",
        "pending_refund_amount",
        "cancelled_refund_amount",
        "net_paid_amount",
        "remaining_amount",
        "overpaid_amount",
        "available_refund_amount",
        "aggregate_status",
    ]
    assert view_columns[0][1:3] == ("uuid", "uuid")
    for row in view_columns[1:12]:
        assert row[1:5] == ("numeric", "numeric", 12, 2)
    assert view_columns[12][1:3] == ("text", "text")

    row = _fetchall(
        url,
        """
        SELECT total_amount, confirmed_amount, awaiting_amount, voided_amount,
               completed_refund_amount, pending_refund_amount,
               cancelled_refund_amount, net_paid_amount, remaining_amount,
               overpaid_amount, available_refund_amount, aggregate_status
        FROM request_payment_summary
        WHERE request_id = :id
        """,
        {"id": request_id},
    )[0]
    assert tuple(str(value) if value is not None else None for value in row) == (
        "100.00",
        "50.00",
        "0.00",
        "0.00",
        "0.00",
        "10.00",
        "0.00",
        "50.00",
        "50.00",
        "0.00",
        "40.00",
        "partially_paid",
    )


def test_receipt_versions_internal_replacement_and_direct_update_guard(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids, total_amount="100.00")
    payment_id = _insert_payment(url, ids, request_id, amount="100.00")

    group_a = uuid.uuid4()
    first_id = _insert_receipt(
        url,
        ids,
        request_id,
        group_a,
        version_no=1,
        upload_source="free-form technical source",
    )
    second_id = _insert_receipt(
        url,
        ids,
        request_id,
        group_a,
        version_no=2,
    )
    rows = _fetchall(
        url,
        """
        SELECT id, version_no, is_current, replaced_at
        FROM receipts
        WHERE receipt_group_id = :group_id
        ORDER BY version_no
        """,
        {"group_id": group_a},
    )
    assert len(rows) == 2
    assert rows[0][0] == first_id
    assert rows[0][1] == 1
    assert rows[0][2] is False
    assert rows[0][3] is not None
    assert rows[1][0] == second_id
    assert rows[1][1] == 2
    assert rows[1][2] is True
    assert rows[1][3] is None
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipts WHERE receipt_group_id = :group_id "
            "AND is_current",
            {"group_id": group_a},
        )
        == 1
    )

    # Direct UPDATE of is_current or replaced_at must remain forbidden.
    exc = _expect_integrity_error(
        url,
        "UPDATE receipts SET is_current = false WHERE id = :id",
        {"id": second_id},
    )
    assert "only allowed for NULL -> payment_id binding" in str(exc)
    exc = _expect_integrity_error(
        url,
        "UPDATE receipts SET replaced_at = now() WHERE id = :id",
        {"id": second_id},
    )
    assert "only allowed for NULL -> payment_id binding" in str(exc)
    exc = _expect_integrity_error(
        url,
        "UPDATE receipts SET is_current = false, replaced_at = now() "
        "WHERE id = :id",
        {"id": second_id},
    )
    assert "only allowed for NULL -> payment_id binding" in str(exc)
    rows = _fetchall(
        url,
        "SELECT is_current, replaced_at FROM receipts WHERE id = :id",
        {"id": second_id},
    )
    assert rows == [(True, None)]

    # Multiple independent groups may belong to the same payment.
    group_b = uuid.uuid4()
    group_c = uuid.uuid4()
    _insert_receipt(
        url,
        ids,
        request_id,
        group_b,
        payment_id=payment_id,
    )
    _insert_receipt(
        url,
        ids,
        request_id,
        group_c,
        payment_id=payment_id,
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipts WHERE payment_id = :payment_id",
            {"payment_id": payment_id},
        )
        == 2
    )
    assert _scalar(url, "SELECT count(*) FROM receipt_group_history") == 0

    # Client uploads are allowed and arbitrary upload_source text is accepted.
    group_d = uuid.uuid4()
    _insert_receipt(
        url,
        ids,
        request_id,
        group_d,
        uploaded_by_type="client",
        upload_source="another free-form source",
    )
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipts
            (id, request_id, receipt_group_id, version_no, storage_key,
             upload_source, uploaded_by_type, uploaded_by_admin_id)
        VALUES
            (:id, :request_id, :group_id, 1, :storage_key, 'src', 'client',
             :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "group_id": uuid.uuid4(),
            "storage_key": f"invalid/{uuid.uuid4()}",
            "admin_id": ids["admin"],
        },
    )
    assert "ck_receipts_uploaded_by_links" in str(exc)
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipts
            (id, request_id, receipt_group_id, version_no, storage_key,
             upload_source, uploaded_by_type, uploaded_by_client_id,
             uploaded_by_admin_id)
        VALUES
            (:id, :request_id, :group_id, 1, :storage_key, 'src', 'bot',
             NULL, :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "group_id": uuid.uuid4(),
            "storage_key": f"invalid/{uuid.uuid4()}",
            "admin_id": ids["admin"],
        },
    )
    assert (
        "ck_receipts_uploaded_by_type" in str(exc)
        or "ck_receipts_uploaded_by_links" in str(exc)
    )

    # version_no checks, non-current inserts, duplicate/increasing versions.
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipts
            (id, request_id, receipt_group_id, version_no, storage_key,
             upload_source, uploaded_by_type, uploaded_by_admin_id)
        VALUES
            (:id, :request_id, :group_id, 0, :storage_key, 'src', 'admin',
             :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "group_id": uuid.uuid4(),
            "storage_key": f"invalid/{uuid.uuid4()}",
            "admin_id": ids["admin"],
        },
    )
    assert "ck_receipts_version_no_positive" in str(exc)
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipts
            (id, request_id, receipt_group_id, version_no, is_current,
             storage_key, upload_source, uploaded_by_type,
             uploaded_by_admin_id)
        VALUES
            (:id, :request_id, :group_id, 1, false, :storage_key, 'src',
             'admin', :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "group_id": uuid.uuid4(),
            "storage_key": f"invalid/{uuid.uuid4()}",
            "admin_id": ids["admin"],
        },
    )
    assert "new receipt version must be current" in str(exc)
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipts
            (id, request_id, receipt_group_id, version_no, storage_key,
             upload_source, uploaded_by_type, uploaded_by_admin_id)
        VALUES
            (:id, :request_id, :group_id, 2, :storage_key, 'src', 'admin',
             :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "group_id": group_a,
            "storage_key": f"invalid/{uuid.uuid4()}",
            "admin_id": ids["admin"],
        },
    )
    assert "must be greater than existing versions" in str(exc) or (
        "uq_receipts_receipt_group_id_version_no" in str(exc)
    )
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipts
            (id, request_id, payment_id, receipt_group_id, version_no,
             storage_key, upload_source, uploaded_by_type,
             uploaded_by_admin_id)
        VALUES
            (:id, :request_id, :payment_id, :group_id, 3, :storage_key, 'src',
             'admin', :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "payment_id": payment_id,
            "group_id": group_a,
            "storage_key": f"invalid/{uuid.uuid4()}",
            "admin_id": ids["admin"],
        },
    )
    assert "payment_id must match its receipt group" in str(exc)
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipts
            (id, request_id, receipt_group_id, version_no, storage_key,
             upload_source, uploaded_by_type, uploaded_by_admin_id)
        VALUES
            (:id, :request_id, :group_id, 3, :storage_key, 'src', 'admin',
             :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "group_id": group_b,
            "storage_key": f"invalid/{uuid.uuid4()}",
            "admin_id": ids["admin"],
        },
    )
    assert "payment_id must match its receipt group" in str(exc)

    # Unique storage key, immutable fields, no DELETE, no TRUNCATE.
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipts
            (id, request_id, receipt_group_id, version_no, storage_key,
             upload_source, uploaded_by_type, uploaded_by_admin_id)
        VALUES
            (:id, :request_id, :group_id, 1, :storage_key, 'src', 'admin',
             :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "group_id": uuid.uuid4(),
            "storage_key": _scalar(
                url,
                "SELECT storage_key FROM receipts WHERE id = :id",
                {"id": first_id},
            ),
            "admin_id": ids["admin"],
        },
    )
    assert "uq_receipts_storage_key" in str(exc)

    for statement in (
        "UPDATE receipts SET storage_key = 'changed' WHERE id = :id",
        "UPDATE receipts SET version_no = 99 WHERE id = :id",
        "UPDATE receipts SET receipt_group_id = :new_group WHERE id = :id",
        "UPDATE receipts SET request_id = :new_request WHERE id = :id",
    ):
        params: dict[str, object] = {"id": first_id}
        if ":new_group" in statement:
            params["new_group"] = uuid.uuid4()
        if ":new_request" in statement:
            params["new_request"] = _insert_request(url, ids, total_amount="0.00")
        _expect_integrity_error(url, statement, params)

    exc = _expect_integrity_error(
        url,
        "DELETE FROM receipts WHERE id = :id",
        {"id": first_id},
    )
    assert "cannot be deleted" in str(exc)
    exc = _expect_integrity_error(url, "TRUNCATE TABLE receipts CASCADE")
    assert "cannot be truncated" in str(exc)
    assert _scalar(url, "SELECT count(*) FROM receipts") == 5


def test_receipts_reject_other_request_and_voided_payment_but_keep_existing(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids, total_amount="100.00")
    other_request_id = _insert_request(url, ids, total_amount="50.00")
    payment_id = _insert_payment(url, ids, request_id, amount="100.00")
    other_payment_id = _insert_payment(
        url,
        ids,
        other_request_id,
        amount="50.00",
    )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipts
            (id, request_id, payment_id, receipt_group_id, version_no,
             storage_key, upload_source, uploaded_by_type,
             uploaded_by_admin_id)
        VALUES
            (:id, :request_id, :payment_id, :group_id, 1, :storage_key,
             'src', 'admin', :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "payment_id": other_payment_id,
            "group_id": uuid.uuid4(),
            "storage_key": f"invalid/{uuid.uuid4()}",
            "admin_id": ids["admin"],
        },
    )
    assert "same request" in str(exc)

    unbound_group = uuid.uuid4()
    _insert_receipt(url, ids, request_id, unbound_group)

    bound_group = uuid.uuid4()
    existing_id = _insert_receipt(
        url,
        ids,
        request_id,
        bound_group,
        payment_id=payment_id,
    )

    _void_payment(url, ids, payment_id)
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipts WHERE id = :id AND payment_id = :p",
            {"id": existing_id, "p": payment_id},
        )
        == 1
    )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipts
            (id, request_id, payment_id, receipt_group_id, version_no,
             storage_key, upload_source, uploaded_by_type,
             uploaded_by_admin_id)
        VALUES
            (:id, :request_id, :payment_id, :group_id, 1, :storage_key,
             'src', 'admin', :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "payment_id": payment_id,
            "group_id": uuid.uuid4(),
            "storage_key": f"invalid/{uuid.uuid4()}",
            "admin_id": ids["admin"],
        },
    )
    assert "voided payment" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipts
            (id, request_id, payment_id, receipt_group_id, version_no,
             storage_key, upload_source, uploaded_by_type,
             uploaded_by_admin_id)
        VALUES
            (:id, :request_id, :payment_id, :group_id, 2, :storage_key,
             'src', 'admin', :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "request_id": request_id,
            "payment_id": payment_id,
            "group_id": bound_group,
            "storage_key": f"invalid/{uuid.uuid4()}",
            "admin_id": ids["admin"],
        },
    )
    assert "voided payment" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        UPDATE receipts
        SET payment_id = :payment_id
        WHERE receipt_group_id = :group_id
        """,
        {"payment_id": payment_id, "group_id": unbound_group},
    )
    assert "voided payment" in str(exc)
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipts WHERE receipt_group_id = :group_id "
            "AND payment_id IS NOT NULL",
            {"group_id": unbound_group},
        )
        == 0
    )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipt_group_history
            (id, receipt_group_id, request_id, old_payment_id, new_payment_id)
        VALUES (:id, :group_id, :request_id, NULL, :payment_id)
        """,
        {
            "id": uuid.uuid4(),
            "group_id": unbound_group,
            "request_id": request_id,
            "payment_id": payment_id,
        },
    )
    assert "voided payment" in str(exc)


def test_receipt_group_binding_history_atomicity_and_guards(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids, total_amount="100.00")
    other_request_id = _insert_request(url, ids, total_amount="100.00")
    payment_id = _insert_payment(url, ids, request_id, amount="100.00")
    payment2_id = _insert_payment(url, ids, request_id, amount="50.00")
    other_payment_id = _insert_payment(
        url,
        ids,
        other_request_id,
        amount="50.00",
    )
    voided_payment_id = _insert_payment(url, ids, request_id, amount="20.00")
    _void_payment(url, ids, voided_payment_id)

    # Successful binding updates all versions and writes one history row.
    group_ok = uuid.uuid4()
    _insert_receipt(url, ids, request_id, group_ok, version_no=1)
    _insert_receipt(url, ids, request_id, group_ok, version_no=2)
    _execute_many(
        url,
        _bind_group_statements(group_ok, request_id, payment_id),
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipts WHERE receipt_group_id = :group_id "
            "AND payment_id = :payment_id",
            {"group_id": group_ok, "payment_id": payment_id},
        )
        == 2
    )
    history = _fetchall(
        url,
        """
        SELECT request_id, old_payment_id, new_payment_id
        FROM receipt_group_history
        WHERE receipt_group_id = :group_id
        """,
        {"group_id": group_ok},
    )
    assert history == [(request_id, None, payment_id)]

    # History first, then all receipts in the same transaction is also atomic.
    group_reverse = uuid.uuid4()
    _insert_receipt(url, ids, request_id, group_reverse, version_no=1)
    _insert_receipt(url, ids, request_id, group_reverse, version_no=2)
    _execute_many(
        url,
        list(reversed(_bind_group_statements(group_reverse, request_id, payment2_id))),
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipts WHERE receipt_group_id = :group_id "
            "AND payment_id = :payment_id",
            {"group_id": group_reverse, "payment_id": payment2_id},
        )
        == 2
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipt_group_history "
            "WHERE receipt_group_id = :group_id",
            {"group_id": group_reverse},
        )
        == 1
    )

    # A group loaded directly with a payment has no history record.
    direct_group = uuid.uuid4()
    _insert_receipt(
        url,
        ids,
        request_id,
        direct_group,
        payment_id=payment_id,
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipt_group_history "
            "WHERE receipt_group_id = :group_id",
            {"group_id": direct_group},
        )
        == 0
    )

    # Missing history: deferred check rejects and rolls back the binding.
    group_no_history = uuid.uuid4()
    _insert_receipt(url, ids, request_id, group_no_history, version_no=1)
    exc = _expect_integrity_error_many(
        url,
        [
            (
                """
                UPDATE receipts SET payment_id = :payment_id
                WHERE receipt_group_id = :group_id
                """,
                {"payment_id": payment_id, "group_id": group_no_history},
            )
        ],
    )
    assert "requires exactly one receipt_group_history record" in str(exc)
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipts WHERE receipt_group_id = :group_id "
            "AND payment_id IS NULL",
            {"group_id": group_no_history},
        )
        == 1
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipt_group_history "
            "WHERE receipt_group_id = :group_id",
            {"group_id": group_no_history},
        )
        == 0
    )

    # Partial version update with history: deferred consistency rejects all.
    group_partial = uuid.uuid4()
    partial_first = _insert_receipt(
        url,
        ids,
        request_id,
        group_partial,
        version_no=1,
    )
    _insert_receipt(url, ids, request_id, group_partial, version_no=2)
    exc = _expect_integrity_error_many(
        url,
        [
            (
                """
                UPDATE receipts SET payment_id = :payment_id
                WHERE id = :id
                """,
                {"payment_id": payment_id, "id": partial_first},
            ),
            (
                """
                INSERT INTO receipt_group_history
                    (id, receipt_group_id, request_id, old_payment_id,
                     new_payment_id)
                VALUES (:id, :group_id, :request_id, NULL, :payment_id)
                """,
                {
                    "id": uuid.uuid4(),
                    "group_id": group_partial,
                    "request_id": request_id,
                    "payment_id": payment_id,
                },
            ),
        ],
    )
    assert "receipt" in str(exc).lower()
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipts WHERE receipt_group_id = :group_id "
            "AND payment_id IS NULL",
            {"group_id": group_partial},
        )
        == 2
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipt_group_history "
            "WHERE receipt_group_id = :group_id",
            {"group_id": group_partial},
        )
        == 0
    )

    # History without a receipt group is rejected at commit.
    missing_group = uuid.uuid4()
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipt_group_history
            (id, receipt_group_id, request_id, old_payment_id, new_payment_id)
        VALUES (:id, :group_id, :request_id, NULL, :payment_id)
        """,
        {
            "id": uuid.uuid4(),
            "group_id": missing_group,
            "request_id": request_id,
            "payment_id": payment_id,
        },
    )
    assert "has no versions" in str(exc)
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipt_group_history "
            "WHERE receipt_group_id = :group_id",
            {"group_id": missing_group},
        )
        == 0
    )

    # Binding update and history with another payment mismatch.
    group_mismatch = uuid.uuid4()
    _insert_receipt(url, ids, request_id, group_mismatch)
    exc = _expect_integrity_error_many(
        url,
        [
            (
                """
                UPDATE receipts SET payment_id = :payment_id
                WHERE receipt_group_id = :group_id
                """,
                {"payment_id": payment_id, "group_id": group_mismatch},
            ),
            (
                """
                INSERT INTO receipt_group_history
                    (id, receipt_group_id, request_id, old_payment_id,
                     new_payment_id)
                VALUES (:id, :group_id, :request_id, NULL, :other_payment_id)
                """,
                {
                    "id": uuid.uuid4(),
                    "group_id": group_mismatch,
                    "request_id": request_id,
                    "other_payment_id": payment2_id,
                },
            ),
        ],
    )
    assert "does not match" in str(exc) or "must be bound to the same" in str(exc)
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipts WHERE receipt_group_id = :group_id "
            "AND payment_id IS NULL",
            {"group_id": group_mismatch},
        )
        == 1
    )

    # Wrong request, non-NULL old_payment_id and non-NULL -> payment binding.
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipt_group_history
            (id, receipt_group_id, request_id, old_payment_id, new_payment_id)
        VALUES (:id, :group_id, :request_id, NULL, :payment_id)
        """,
        {
            "id": uuid.uuid4(),
            "group_id": group_mismatch,
            "request_id": other_request_id,
            "payment_id": payment_id,
        },
    )
    assert "same request" in str(exc)
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipt_group_history
            (id, receipt_group_id, request_id, old_payment_id, new_payment_id)
        VALUES (:id, :group_id, :request_id, NULL, :other_payment_id)
        """,
        {
            "id": uuid.uuid4(),
            "group_id": group_mismatch,
            "request_id": other_request_id,
            "other_payment_id": other_payment_id,
        },
    )
    assert "does not match the bound receipt group" in str(exc)
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipt_group_history
            (id, receipt_group_id, request_id, old_payment_id, new_payment_id)
        VALUES (:id, :group_id, :request_id, :old_payment_id, :payment_id)
        """,
        {
            "id": uuid.uuid4(),
            "group_id": group_mismatch,
            "request_id": request_id,
            "old_payment_id": payment2_id,
            "payment_id": payment_id,
        },
    )
    assert "only receipt group binding from NULL" in str(exc)
    exc = _expect_integrity_error(
        url,
        "UPDATE receipts SET payment_id = :new_payment WHERE id = :id",
        {"new_payment": payment2_id, "id": _insert_receipt(
            url,
            ids,
            request_id,
            uuid.uuid4(),
            payment_id=payment_id,
        )},
    )
    assert "only allowed for NULL -> payment_id binding" in str(exc)

    # Re-binding and unbinding are forbidden; duplicate history is forbidden.
    exc = _expect_integrity_error(
        url,
        "UPDATE receipts SET payment_id = :new_payment WHERE receipt_group_id = :group_id",
        {"new_payment": payment2_id, "group_id": group_ok},
    )
    assert "only allowed for NULL -> payment_id binding" in str(exc)
    exc = _expect_integrity_error(
        url,
        "UPDATE receipts SET payment_id = NULL WHERE receipt_group_id = :group_id",
        {"group_id": group_ok},
    )
    assert "only allowed for NULL -> payment_id binding" in str(exc)
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipt_group_history
            (id, receipt_group_id, request_id, old_payment_id, new_payment_id)
        VALUES (:id, :group_id, :request_id, NULL, :payment_id)
        """,
        {
            "id": uuid.uuid4(),
            "group_id": group_ok,
            "request_id": request_id,
            "payment_id": payment_id,
        },
    )
    assert "already exists" in str(exc)
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO receipt_group_history
            (id, receipt_group_id, request_id, old_payment_id, new_payment_id)
        VALUES (:id, :group_id, :request_id, NULL, :payment_id)
        """,
        {
            "id": uuid.uuid4(),
            "group_id": group_partial,
            "request_id": request_id,
            "payment_id": payment_id,
        },
    )
    assert "receipt" in str(exc).lower()

    # History is append-only and truncate-protected.
    exc = _expect_integrity_error(
        url,
        "UPDATE receipt_group_history SET new_payment_id = :p "
        "WHERE receipt_group_id = :group_id",
        {"p": payment2_id, "group_id": group_ok},
    )
    assert "append-only" in str(exc)
    exc = _expect_integrity_error(
        url,
        "DELETE FROM receipt_group_history WHERE receipt_group_id = :group_id",
        {"group_id": group_ok},
    )
    assert "append-only" in str(exc)
    exc = _expect_integrity_error(
        url,
        "TRUNCATE TABLE receipt_group_history CASCADE",
    )
    assert "cannot be truncated" in str(exc)
    assert _scalar(url, "SELECT count(*) FROM receipt_group_history") == 2

    # Documented limitation: without a receipt_groups table, a manually
    # crafted history row for an initially paid group cannot be distinguished
    # from a genuine late binding.
    limitation_group = uuid.uuid4()
    _insert_receipt(
        url,
        ids,
        request_id,
        limitation_group,
        payment_id=payment_id,
    )
    _insert_history(
        url,
        limitation_group,
        request_id,
        None,
        payment_id,
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipt_group_history "
            "WHERE receipt_group_id = :group_id",
            {"group_id": limitation_group},
        )
        == 1
    )


def test_request_payment_summary_formulas_and_orm_mapping(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)

    # 1. total_amount IS NULL, no financial activity.
    req_null = _insert_request(url, ids, total_amount=None)

    # 2. Free request without payments.
    req_free = _insert_request(url, ids, total_amount="0.00")

    # 3. Free request with an erroneous payment fully returned.
    req_free_refunded = _insert_request(url, ids, total_amount="0.00")
    p_free = _insert_payment(url, ids, req_free_refunded, amount="50.00")
    _confirm_payment(url, ids, p_free)
    r_free = _insert_refund(url, ids, p_free, amount="50.00")
    _complete_refund(url, ids, r_free)

    # 4. Free request overpaid by a positive net payment.
    req_free_overpaid = _insert_request(url, ids, total_amount="0.00")
    p_free_over = _insert_payment(url, ids, req_free_overpaid, amount="50.00")
    _confirm_payment(url, ids, p_free_over)

    # 5. total_amount > 0 with only awaiting and voided payments.
    req_unpaid = _insert_request(url, ids, total_amount="100.00")
    _execute(
        url,
        """
        INSERT INTO request_finance
            (request_id, prepayment_required, prepayment_amount)
        VALUES (:id, true, 10.00)
        """,
        {"id": req_unpaid},
    )
    _insert_payment(url, ids, req_unpaid, amount="30.00")
    p_voided = _insert_payment(url, ids, req_unpaid, amount="20.00")
    _void_payment(url, ids, p_voided)

    # 6. Multiple payments and refunds in all statuses; no row multiplication.
    req_multi = _insert_request(url, ids, total_amount="100.00")
    p_multi_a = _insert_payment(url, ids, req_multi, amount="60.00")
    _confirm_payment(url, ids, p_multi_a)
    p_multi_b = _insert_payment(url, ids, req_multi, amount="50.00")
    _confirm_payment(url, ids, p_multi_b)
    _insert_payment(url, ids, req_multi, amount="25.00")
    p_multi_void = _insert_payment(url, ids, req_multi, amount="10.00")
    _void_payment(url, ids, p_multi_void)

    r_completed = _insert_refund(url, ids, p_multi_a, amount="30.00")
    _complete_refund(url, ids, r_completed)
    _insert_refund(url, ids, p_multi_b, amount="20.00")
    r_cancelled = _insert_refund(url, ids, p_multi_a, amount="15.00")
    _cancel_refund(url, ids, r_cancelled)

    # 7. Exact payment.
    req_paid = _insert_request(url, ids, total_amount="100.00")
    p_paid = _insert_payment(url, ids, req_paid, amount="100.00")
    _confirm_payment(url, ids, p_paid)

    # 8. Overpayment.
    req_overpaid = _insert_request(url, ids, total_amount="100.00")
    p_over = _insert_payment(url, ids, req_overpaid, amount="120.00")
    _confirm_payment(url, ids, p_over)

    # 9. Positive total fully refunded -> unpaid (never refunded status).
    req_refunded = _insert_request(url, ids, total_amount="100.00")
    p_refunded = _insert_payment(url, ids, req_refunded, amount="100.00")
    _confirm_payment(url, ids, p_refunded)
    r_full = _insert_refund(url, ids, p_refunded, amount="100.00")
    _complete_refund(url, ids, r_full)

    rows = {
        row[0]: row[1:]
        for row in _fetchall(
            url,
            """
            SELECT request_id, total_amount, confirmed_amount, awaiting_amount,
                   voided_amount, completed_refund_amount,
                   pending_refund_amount, cancelled_refund_amount,
                   net_paid_amount, remaining_amount, overpaid_amount,
                   available_refund_amount, aggregate_status
            FROM request_payment_summary
            """,
        )
    }
    assert set(rows) == {
        req_null,
        req_free,
        req_free_refunded,
        req_free_overpaid,
        req_unpaid,
        req_multi,
        req_paid,
        req_overpaid,
        req_refunded,
    }
    assert all(
        row[11] != "refunded" for row in rows.values()
    )

    def normalized(request_id: uuid.UUID) -> tuple[str | None, ...]:
        return tuple(
            None if value is None else str(value) for value in rows[request_id]
        )

    assert normalized(req_null) == (
        None,
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        None,
        None,
        "0.00",
        None,
    )
    assert normalized(req_free) == (
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "paid",
    )
    assert normalized(req_free_refunded) == (
        "0.00",
        "50.00",
        "0.00",
        "0.00",
        "50.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "paid",
    )
    assert normalized(req_free_overpaid) == (
        "0.00",
        "50.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "50.00",
        "0.00",
        "50.00",
        "50.00",
        "overpaid",
    )
    assert normalized(req_unpaid) == (
        "100.00",
        "0.00",
        "30.00",
        "20.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "100.00",
        "0.00",
        "0.00",
        "unpaid",
    )
    assert normalized(req_multi) == (
        "100.00",
        "110.00",
        "25.00",
        "10.00",
        "30.00",
        "20.00",
        "15.00",
        "80.00",
        "20.00",
        "0.00",
        "60.00",
        "partially_paid",
    )
    assert normalized(req_paid) == (
        "100.00",
        "100.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "100.00",
        "0.00",
        "0.00",
        "100.00",
        "paid",
    )
    assert normalized(req_overpaid) == (
        "100.00",
        "120.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "0.00",
        "120.00",
        "0.00",
        "20.00",
        "120.00",
        "overpaid",
    )
    assert normalized(req_refunded) == (
        "100.00",
        "100.00",
        "0.00",
        "0.00",
        "100.00",
        "0.00",
        "0.00",
        "0.00",
        "100.00",
        "0.00",
        "0.00",
        "unpaid",
    )

    async def read_with_orm() -> RequestPaymentSummary:
        engine = create_async_engine(url, poolclass=NullPool)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with session_factory() as session:
                result = await session.execute(
                    select(RequestPaymentSummary).where(
                        RequestPaymentSummary.request_id == req_multi
                    )
                )
                return result.scalar_one()
        finally:
            await engine.dispose()

    summary = asyncio.run(read_with_orm())
    assert summary.request_id == req_multi
    assert str(summary.total_amount) == "100.00"
    assert str(summary.confirmed_amount) == "110.00"
    assert str(summary.net_paid_amount) == "80.00"
    assert str(summary.available_refund_amount) == "60.00"
    assert str(summary.remaining_amount) == "20.00"
    assert str(summary.overpaid_amount) == "0.00"
    assert summary.aggregate_status == "partially_paid"

    async def read_nullable_with_orm() -> RequestPaymentSummary:
        engine = create_async_engine(url, poolclass=NullPool)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        try:
            async with session_factory() as session:
                result = await session.execute(
                    select(RequestPaymentSummary).where(
                        RequestPaymentSummary.request_id == req_null
                    )
                )
                return result.scalar_one()
        finally:
            await engine.dispose()

    nullable_summary = asyncio.run(read_nullable_with_orm())
    assert nullable_summary.total_amount is None
    assert nullable_summary.remaining_amount is None
    assert nullable_summary.overpaid_amount is None
    assert nullable_summary.aggregate_status is None


def test_downgrade_0007_to_0006_empty_roundtrip_and_stage1_data(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids, total_amount="100.00")
    payment_id = _insert_payment(url, ids, request_id, amount="100.00")
    _confirm_payment(url, ids, payment_id)

    downgrade_database(url, "0006")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0006"
    assert _scalar(url, "SELECT to_regclass('public.receipts')") is None
    assert (
        _scalar(url, "SELECT to_regclass('public.receipt_group_history')")
        is None
    )
    assert (
        _scalar(url, "SELECT to_regclass('public.request_payment_summary')")
        is None
    )
    for function in STAGE2_FUNCTIONS:
        assert (
            _scalar(
                url,
                "SELECT to_regprocedure(:signature)",
                {"signature": f"public.{function}()"},
            )
            is None
        )
    for table in ("receipts", "receipt_group_history"):
        assert (
            _scalar(
                url,
                "SELECT count(*) FROM pg_trigger t "
                "JOIN pg_class c ON c.oid = t.tgrelid "
                "WHERE NOT t.tgisinternal AND c.relname = :table",
                {"table": table},
            )
            == 0
        )

    # Stage 1 data, functions and triggers remain intact.
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM payments WHERE id = :id "
            "AND status = 'confirmed'",
            {"id": payment_id},
        )
        == 1
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM requests WHERE id = :id "
            "AND total_amount = 100.00",
            {"id": request_id},
        )
        == 1
    )
    for function in (
        "prevent_financial_history_mutation",
        "prevent_financial_delete",
        "prevent_financial_truncate",
        "enforce_payments_mutation",
    ):
        assert (
            _scalar(
                url,
                "SELECT to_regprocedure(:signature)",
                {"signature": f"public.{function}()"},
            )
            is not None
        )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid "
            "WHERE NOT t.tgisinternal "
            "AND c.relname = 'payments' "
            "AND t.tgname = 'trg_payments_mutation'",
        )
        == 1
    )

    upgrade_database(url, "0007")
    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0007"
    assert (
        _scalar(url, "SELECT to_regclass('public.request_payment_summary')")
        is not None
    )
    assert _scalar(url, "SELECT count(*) FROM receipts") == 0
    assert _scalar(url, "SELECT count(*) FROM receipt_group_history") == 0
    assert _scalar(
        url,
        "SELECT aggregate_status FROM request_payment_summary "
        "WHERE request_id = :id",
        {"id": request_id},
    ) == "paid"


def test_downgrade_0007_refuses_when_receipts_exist(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids, total_amount="100.00")
    group_id = uuid.uuid4()
    _insert_receipt(url, ids, request_id, group_id)

    with pytest.raises((CommandError, SQLAlchemyError)) as exc_info:
        downgrade_database(url, "0006")
    assert "receipts is not empty" in _exception_chain_text(exc_info.value)

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0007"
    assert (
        _scalar(url, "SELECT to_regclass('public.request_payment_summary')")
        is not None
    )
    assert _scalar(url, "SELECT count(*) FROM receipts") == 1
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM receipts WHERE receipt_group_id = :group_id",
            {"group_id": group_id},
        )
        == 1
    )


def test_downgrade_0007_refuses_when_receipt_group_history_exists(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids, total_amount="100.00")
    payment_id = _insert_payment(url, ids, request_id, amount="100.00")
    group_id = uuid.uuid4()
    _insert_receipt(url, ids, request_id, group_id)
    _execute_many(url, _bind_group_statements(group_id, request_id, payment_id))
    assert _scalar(url, "SELECT count(*) FROM receipt_group_history") == 1

    # Test-only setup: remove receipts while keeping history to exercise the
    # history-specific downgrade guard.
    _execute(url, "ALTER TABLE receipts DISABLE TRIGGER USER")
    try:
        _execute(
            url,
            "DELETE FROM receipts WHERE receipt_group_id = :group_id",
            {"group_id": group_id},
        )
    finally:
        _execute(url, "ALTER TABLE receipts ENABLE TRIGGER USER")

    with pytest.raises((CommandError, SQLAlchemyError)) as exc_info:
        downgrade_database(url, "0006")
    assert "receipt_group_history is not empty" in _exception_chain_text(
        exc_info.value
    )

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0007"
    assert (
        _scalar(url, "SELECT to_regclass('public.request_payment_summary')")
        is not None
    )
    assert _scalar(url, "SELECT count(*) FROM receipt_group_history") == 1
