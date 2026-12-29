"""Integration tests for D-088 Phase 6 Stage 1 financial schema and guards."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from alembic.util.exc import CommandError
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

PHASE6_TABLES = {
    "request_finance_history",
    "payments",
    "payment_history",
    "payment_refunds",
    "payment_refund_history",
}

HISTORY_TABLES = (
    "request_finance_history",
    "payment_history",
    "payment_refund_history",
)

PROTECTED_FINANCIAL_TABLES = (
    "request_finance",
    "payments",
    "payment_refunds",
)

ALL_TRUNCATE_GUARDED_TABLES = (
    "request_finance",
    "request_finance_history",
    "payments",
    "payment_history",
    "payment_refunds",
    "payment_refund_history",
)

FINANCIAL_FUNCTIONS = {
    "prevent_financial_history_mutation",
    "prevent_financial_delete",
    "prevent_financial_truncate",
    "enforce_request_finance_conditions",
    "enforce_requests_total_amount_conditions",
    "enforce_payments_mutation",
    "enforce_payment_refunds_mutation",
}

FINANCIAL_TRIGGERS = {
    ("request_finance", "trg_request_finance_conditions"),
    ("request_finance", "trg_request_finance_delete_guard"),
    ("request_finance", "trg_request_finance_truncate_guard"),
    ("requests", "trg_requests_total_amount_guard"),
    ("payments", "trg_payments_mutation"),
    ("payments", "trg_payments_delete_guard"),
    ("payments", "trg_payments_truncate_guard"),
    ("payment_refunds", "trg_payment_refunds_mutation"),
    ("payment_refunds", "trg_payment_refunds_delete_guard"),
    ("payment_refunds", "trg_payment_refunds_truncate_guard"),
    ("request_finance_history", "trg_request_finance_history_append_only"),
    ("request_finance_history", "trg_request_finance_history_truncate_guard"),
    ("payment_history", "trg_payment_history_append_only"),
    ("payment_history", "trg_payment_history_truncate_guard"),
    ("payment_refund_history", "trg_payment_refund_history_append_only"),
    ("payment_refund_history", "trg_payment_refund_history_truncate_guard"),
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
                VALUES (:id, 'phase6_location', 'Phase 6 location', 'Address',
                        'Europe/Moscow')
                """,
                {"id": ids["location"]},
            ),
            (
                """
                INSERT INTO sources (id, code, title)
                VALUES (:id, 'phase6_source', 'Phase 6 source')
                """,
                {"id": ids["source"]},
            ),
            (
                "INSERT INTO clients (id, first_name) VALUES (:id, 'Phase 6 Client')",
                {"id": ids["client"]},
            ),
            (
                """
                INSERT INTO admin_users (id, login, password_hash, role)
                VALUES (:id, 'phase6_admin', 'hash', 'admin')
                """,
                {"id": ids["admin"]},
            ),
            (
                """
                INSERT INTO admin_users (id, login, password_hash, role)
                VALUES (:id, 'phase6_admin2', 'hash', 'owner')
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
    public_no: str = "2026-000001",
    direction: str = "service",
    status: str = "new",
    total_amount: str | None = None,
) -> uuid.UUID:
    request_id = request_id or uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO requests
            (id, public_no, direction, source_id, client_id, location_id,
             status, total_amount)
        VALUES
            (:id, :public_no, :direction, :source_id, :client_id,
             :location_id, :status,
             CAST(CAST(:total_amount AS text) AS numeric(12, 2)))
        """,
        {
            "id": request_id,
            "public_no": public_no,
            "direction": direction,
            "source_id": ids["source"],
            "client_id": ids["client"],
            "location_id": ids["location"],
            "status": status,
            "total_amount": total_amount,
        },
    )
    return request_id


def _insert_request_finance(
    url: URL,
    request_id: uuid.UUID,
    *,
    prepayment_required: bool = False,
    prepayment_amount: str = "0.00",
) -> None:
    _execute(
        url,
        """
        INSERT INTO request_finance
            (request_id, prepayment_required, prepayment_amount)
        VALUES
            (:request_id, :prepayment_required,
             CAST(CAST(:prepayment_amount AS text) AS numeric(12, 2)))
        """,
        {
            "request_id": request_id,
            "prepayment_required": prepayment_required,
            "prepayment_amount": prepayment_amount,
        },
    )


def _insert_payment(
    url: URL,
    ids: dict[str, uuid.UUID],
    request_id: uuid.UUID,
    *,
    amount: str = "100.00",
    created_by: str = "admin",
    kind: str | None = None,
    method: str | None = None,
    comment: str | None = None,
) -> uuid.UUID:
    payment_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO payments
            (id, request_id, kind, amount, method, status, comment,
             created_by_type, created_by_client_id, created_by_admin_id)
        VALUES
            (:id, :request_id, :kind,
             CAST(CAST(:amount AS text) AS numeric(12, 2)), :method,
             'awaiting_verification', :comment, :created_by_type,
             CAST(:client_id AS uuid), CAST(:admin_id AS uuid))
        """,
        {
            "id": payment_id,
            "request_id": request_id,
            "kind": kind,
            "amount": amount,
            "method": method,
            "comment": comment,
            "created_by_type": created_by,
            "client_id": ids["client"] if created_by == "client" else None,
            "admin_id": ids["admin"] if created_by == "admin" else None,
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


def _insert_refund(
    url: URL,
    payment_id: uuid.UUID,
    admin_id: uuid.UUID,
    *,
    amount: str = "60.00",
    reason: str | None = None,
) -> uuid.UUID:
    refund_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO payment_refunds
            (id, payment_id, amount, status, reason, created_by_admin_id)
        VALUES
            (:id, :payment_id,
             CAST(CAST(:amount AS text) AS numeric(12, 2)),
             'pending', :reason, :admin_id)
        """,
        {
            "id": refund_id,
            "payment_id": payment_id,
            "amount": amount,
            "reason": reason,
            "admin_id": admin_id,
        },
    )
    return refund_id


def test_upgrade_0005_to_0006_backfills_total_amount_and_keeps_history_empty(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0005")
    url = fresh_database_url
    ids = _seed_dependencies(url)

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0005"
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'requests' "
            "AND column_name = 'total_amount'",
        )
        == 0
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'request_finance' "
            "AND column_name = 'total_amount'",
        )
        == 1
    )

    no_finance_id = uuid.uuid4()
    zero_id = uuid.uuid4()
    amount_id = uuid.uuid4()
    _execute_many(
        url,
        [
            (
                """
                INSERT INTO requests
                    (id, public_no, direction, source_id, client_id,
                     location_id, status)
                VALUES
                    (:id, '2026-000101', 'service', :source_id, :client_id,
                     :location_id, 'new')
                """,
                {
                    "id": no_finance_id,
                    "source_id": ids["source"],
                    "client_id": ids["client"],
                    "location_id": ids["location"],
                },
            ),
            (
                """
                INSERT INTO requests
                    (id, public_no, direction, source_id, client_id,
                     location_id, status)
                VALUES
                    (:id, '2026-000102', 'service', :source_id, :client_id,
                     :location_id, 'new')
                """,
                {
                    "id": zero_id,
                    "source_id": ids["source"],
                    "client_id": ids["client"],
                    "location_id": ids["location"],
                },
            ),
            (
                """
                INSERT INTO requests
                    (id, public_no, direction, source_id, client_id,
                     location_id, status)
                VALUES
                    (:id, '2026-000103', 'service', :source_id, :client_id,
                     :location_id, 'new')
                """,
                {
                    "id": amount_id,
                    "source_id": ids["source"],
                    "client_id": ids["client"],
                    "location_id": ids["location"],
                },
            ),
            (
                """
                INSERT INTO request_finance
                    (request_id, total_amount, prepayment_required,
                     prepayment_amount)
                VALUES (:id, 0.00, false, 0.00)
                """,
                {"id": zero_id},
            ),
            (
                """
                INSERT INTO request_finance
                    (request_id, total_amount, prepayment_required,
                     prepayment_amount)
                VALUES (:id, 1500.25, true, 300.10)
                """,
                {"id": amount_id},
            ),
        ],
    )

    upgrade_database(url, "0006")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0006"
    tables = {
        row[0]
        for row in _fetchall(
            url,
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'",
        )
    }
    assert PHASE6_TABLES <= tables
    assert not any(name.startswith("receipt") for name in tables)
    assert (
        _scalar(url, "SELECT to_regclass('public.request_payment_summary')")
        is None
    )

    rows = _fetchall(
        url,
        """
        SELECT public_no, total_amount
        FROM requests
        WHERE id IN (:a, :b, :c)
        ORDER BY public_no
        """,
        {"a": no_finance_id, "b": zero_id, "c": amount_id},
    )
    assert [(row[0], None if row[1] is None else str(row[1])) for row in rows] == [
        ("2026-000101", None),
        ("2026-000102", "0.00"),
        ("2026-000103", "1500.25"),
    ]

    finance_rows = _fetchall(
        url,
        """
        SELECT prepayment_required, prepayment_amount
        FROM request_finance
        WHERE request_id IN (:a, :b)
        ORDER BY request_id
        """,
        {"a": zero_id, "b": amount_id},
    )
    assert {(row[0], str(row[1])) for row in finance_rows} == {
        (False, "0.00"),
        (True, "300.10"),
    }
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'request_finance' "
            "AND column_name = 'total_amount'",
        )
        == 0
    )
    for table in PHASE6_TABLES:
        assert _scalar(url, f"SELECT count(*) FROM {table}") == 0

    assert _scalar(
        url,
        "SELECT count(*) FROM pg_constraint "
        "WHERE conname IN ('ck_request_finance_total_amount_non_negative', "
        "'ck_request_finance_prepayment_range')",
    ) == 0
    assert _scalar(
        url,
        "SELECT count(*) FROM pg_constraint "
        "WHERE conname = 'ck_request_finance_prepayment_amount_non_negative'",
    ) == 1
    assert _scalar(
        url,
        "SELECT count(*) FROM pg_constraint "
        "WHERE conname = 'ck_requests_total_amount_non_negative'",
    ) == 1

    functions = {
        _text(row[0]): _text(row[1])
        for row in _fetchall(
            url,
            """
            SELECT p.proname, p.provolatile
            FROM pg_proc p
            JOIN pg_namespace n ON n.oid = p.pronamespace
            WHERE n.nspname = 'public'
              AND p.proname = ANY(:names)
            """,
            {"names": sorted(FINANCIAL_FUNCTIONS)},
        )
    }
    assert set(functions) == FINANCIAL_FUNCTIONS
    assert set(functions.values()) == {"v"}

    triggers = {
        (_text(row[0]), _text(row[1]))
        for row in _fetchall(
            url,
            """
            SELECT c.relname, t.tgname
            FROM pg_trigger t
            JOIN pg_class c ON c.oid = t.tgrelid
            WHERE NOT t.tgisinternal
              AND c.relname = ANY(:tables)
            """,
            {"tables": sorted(PHASE6_TABLES | {"request_finance", "requests"})},
        )
    }
    assert FINANCIAL_TRIGGERS <= triggers


def test_request_finance_conditions_history_and_delete_guards(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0006")
    url = fresh_database_url

    public_tables = {
        row[0]
        for row in _fetchall(
            url,
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'",
        )
    }
    assert not any(name.startswith("receipt") for name in public_tables)
    assert _scalar(url, "SELECT to_regclass('public.request_payment_summary')") is None

    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids, total_amount=None)
    other_request_id = _insert_request(
        url,
        ids,
        public_no="2026-000002",
        total_amount=None,
    )

    _insert_request_finance(url, request_id)
    row = _fetchall(
        url,
        """
        SELECT prepayment_required, prepayment_amount
        FROM request_finance
        WHERE request_id = :id
        """,
        {"id": request_id},
    )[0]
    assert row[0] is False and str(row[1]) == "0.00"

    exc = _expect_integrity_error(
        url,
        "UPDATE request_finance SET request_id = :other "
        "WHERE request_id = :id",
        {"id": request_id, "other": other_request_id},
    )
    assert "request_finance.request_id is immutable" in str(exc)

    exc = _expect_integrity_error(
        url,
        "UPDATE request_finance SET prepayment_amount = 1.00 "
        "WHERE request_id = :id",
        {"id": request_id},
    )
    assert "prepayment_amount must be 0 when total_amount is NULL" in str(exc)

    _execute(
        url,
        "UPDATE requests SET total_amount = 1000.00 WHERE id = :id",
        {"id": request_id},
    )
    _execute(
        url,
        "UPDATE request_finance SET prepayment_amount = 300.00 "
        "WHERE request_id = :id",
        {"id": request_id},
    )

    exc = _expect_integrity_error(
        url,
        "UPDATE request_finance SET prepayment_amount = 1000.01 "
        "WHERE request_id = :id",
        {"id": request_id},
    )
    assert "prepayment_amount cannot exceed requests.total_amount" in str(exc)

    exc = _expect_integrity_error(
        url,
        "UPDATE requests SET total_amount = 200.00 WHERE id = :id",
        {"id": request_id},
    )
    assert "prepayment_amount cannot exceed requests.total_amount" in str(exc)

    exc = _expect_integrity_error(
        url,
        "UPDATE requests SET total_amount = NULL WHERE id = :id",
        {"id": request_id},
    )
    assert "prepayment_amount must be 0 when total_amount is NULL" in str(exc)

    # Check constraint name is checked on a request without request_finance:
    # when a finance row exists the BEFORE trigger rejects the pairing first.
    exc = _expect_integrity_error(
        url,
        "UPDATE requests SET total_amount = -1.00 WHERE id = :id",
        {"id": other_request_id},
    )
    assert "ck_requests_total_amount_non_negative" in str(exc)

    exc = _expect_integrity_error(
        url,
        "UPDATE request_finance SET prepayment_amount = -1.00 "
        "WHERE request_id = :id",
        {"id": request_id},
    )
    assert "ck_request_finance_prepayment_amount_non_negative" in str(exc)

    _execute(
        url,
        "UPDATE request_finance SET prepayment_amount = 0.00 "
        "WHERE request_id = :id",
        {"id": request_id},
    )
    _execute(
        url,
        "UPDATE requests SET total_amount = NULL WHERE id = :id",
        {"id": request_id},
    )

    # Triggers never fabricate history entries.
    assert _scalar(
        url,
        "SELECT count(*) FROM request_finance_history WHERE request_id = :id",
        {"id": request_id},
    ) == 0

    exc = _expect_integrity_error(
        url,
        "DELETE FROM request_finance WHERE request_id = :id",
        {"id": request_id},
    )
    assert "cannot be deleted" in str(exc)
    exc = _expect_integrity_error(url, "TRUNCATE TABLE request_finance CASCADE")
    assert "cannot be truncated" in str(exc)


def test_payments_transitions_immutability_and_guards(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0006")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids)
    other_request_id = _insert_request(
        url,
        ids,
        public_no="2026-000002",
    )

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO payments
            (id, request_id, amount, status, created_by_type,
             created_by_admin_id)
        VALUES
            (:id, :request_id, 100.00, 'confirmed', 'admin', :admin_id)
        """,
        {"id": uuid.uuid4(), "request_id": request_id, "admin_id": ids["admin"]},
    )
    assert "new payment must start in awaiting_verification" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO payments
            (id, request_id, amount, status, created_by_type,
             created_by_client_id)
        VALUES
            (:id, :request_id, 100.00, 'awaiting_verification', 'client', NULL)
        """,
        {"id": uuid.uuid4(), "request_id": request_id},
    )
    assert "ck_payments_created_by_links" in str(exc)

    payment_id = _insert_payment(
        url,
        ids,
        request_id,
        amount="100.00",
        kind="rental",
        method="cash",
        comment="initial",
    )
    _execute(
        url,
        "UPDATE payments SET amount = 120.00 WHERE id = :id",
        {"id": payment_id},
    )
    assert str(
        _scalar(url, "SELECT amount FROM payments WHERE id = :id", {"id": payment_id})
    ) == "120.00"

    for statement, params, expected in (
        (
            "UPDATE payments SET status = 'confirmed', "
            "confirmed_by_admin_id = :admin_id, confirmed_at = now(), "
            "amount = 130.00 WHERE id = :id",
            {"id": payment_id, "admin_id": ids["admin"]},
            "payment amount cannot change during status transition",
        ),
        (
            "UPDATE payments SET confirmed_by_admin_id = :admin_id, "
            "confirmed_at = now() WHERE id = :id",
            {"id": payment_id, "admin_id": ids["admin"]},
            "payment finalization fields require a status transition",
        ),
        (
            "UPDATE payments SET request_id = :other WHERE id = :id",
            {"id": payment_id, "other": other_request_id},
            "payment identity and creation audit fields are immutable",
        ),
        (
            "UPDATE payments SET kind = 'changed' WHERE id = :id",
            {"id": payment_id},
            "payment identity and creation audit fields are immutable",
        ),
        (
            "UPDATE payments SET method = 'card' WHERE id = :id",
            {"id": payment_id},
            "payment identity and creation audit fields are immutable",
        ),
        (
            "UPDATE payments SET comment = 'changed' WHERE id = :id",
            {"id": payment_id},
            "payment identity and creation audit fields are immutable",
        ),
        (
            "UPDATE payments SET created_by_admin_id = NULL, "
            "created_by_type = 'client' WHERE id = :id",
            {"id": payment_id},
            "payment identity and creation audit fields are immutable",
        ),
    ):
        exc = _expect_integrity_error(url, statement, params)
        assert expected in str(exc)

    _confirm_payment(url, ids, payment_id)
    confirmed = _fetchall(
        url,
        """
        SELECT status, amount, confirmed_by_admin_id, confirmed_at IS NOT NULL,
               voided_by_admin_id, voided_at, void_reason
        FROM payments
        WHERE id = :id
        """,
        {"id": payment_id},
    )[0]
    assert confirmed[0] == "confirmed"
    assert str(confirmed[1]) == "120.00"
    assert confirmed[2] == ids["admin"]
    assert confirmed[3] is True
    assert confirmed[4:] == (None, None, None)

    for statement in (
        "UPDATE payments SET amount = 121.00 WHERE id = :id",
        "UPDATE payments SET status = 'voided', voided_by_admin_id = NULL "
        "WHERE id = :id",
        "UPDATE payments SET comment = 'changed' WHERE id = :id",
    ):
        exc = _expect_integrity_error(url, statement, {"id": payment_id})
        assert "confirmed or voided payment is immutable" in str(exc)

    assert _scalar(
        url,
        "SELECT count(*) FROM payment_history WHERE payment_id = :id",
        {"id": payment_id},
    ) == 0

    void_id = _insert_payment(
        url,
        ids,
        request_id,
        amount="50.00",
        created_by="client",
    )
    exc = _expect_integrity_error(
        url,
        """
        UPDATE payments
        SET status = 'voided',
            voided_by_admin_id = :admin_id,
            voided_at = now(),
            void_reason = NULL
        WHERE id = :id
        """,
        {"id": void_id, "admin_id": ids["admin"]},
    )
    assert "ck_payments_status_fields" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        UPDATE payments
        SET status = 'voided',
            voided_by_admin_id = :admin_id,
            voided_at = now(),
            void_reason = '   '
        WHERE id = :id
        """,
        {"id": void_id, "admin_id": ids["admin"]},
    )
    assert "ck_payments_status_fields" in str(exc)

    _execute(
        url,
        """
        UPDATE payments
        SET status = 'voided',
            voided_by_admin_id = :admin_id,
            voided_at = now(),
            void_reason = 'duplicate'
        WHERE id = :id
        """,
        {"id": void_id, "admin_id": ids["admin"]},
    )
    exc = _expect_integrity_error(
        url,
        "UPDATE payments SET void_reason = 'other' WHERE id = :id",
        {"id": void_id},
    )
    assert "confirmed or voided payment is immutable" in str(exc)

    exc = _expect_integrity_error(
        url,
        "DELETE FROM payments WHERE id = :id",
        {"id": payment_id},
    )
    assert "cannot be deleted" in str(exc)
    exc = _expect_integrity_error(url, "TRUNCATE TABLE payments CASCADE")
    assert "cannot be truncated" in str(exc)
    assert _scalar(url, "SELECT count(*) FROM payments") == 2


def test_payment_history_matrix_and_append_only_guards(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0006")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids)
    payment_id = _insert_payment(url, ids, request_id, amount="100.00")

    base_valid = [
        (
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, old_status, new_status,
                 old_amount, new_amount, actor_type, actor_client_id,
                 actor_admin_id, reason)
            VALUES
                (:id, :payment_id, 'payment_created', NULL,
                 'awaiting_verification', NULL, 100.00, 'admin', NULL,
                 :admin_id, NULL)
            """,
            {"id": uuid.uuid4(), "payment_id": payment_id, "admin_id": ids["admin"]},
        ),
        (
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, old_status, new_status,
                 old_amount, new_amount, actor_type, actor_client_id,
                 actor_admin_id, reason)
            VALUES
                (:id, :payment_id, 'payment_created', NULL,
                 'awaiting_verification', NULL, 100.00, 'client',
                 :client_id, NULL, NULL)
            """,
            {
                "id": uuid.uuid4(),
                "payment_id": payment_id,
                "client_id": ids["client"],
            },
        ),
        (
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, old_status, new_status,
                 old_amount, new_amount, actor_type, actor_admin_id)
            VALUES
                (:id, :payment_id, 'payment_amount_changed',
                 'awaiting_verification', 'awaiting_verification',
                 100.00, 120.00, 'admin', :admin_id)
            """,
            {"id": uuid.uuid4(), "payment_id": payment_id, "admin_id": ids["admin"]},
        ),
        (
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, old_status, new_status,
                 old_amount, new_amount, actor_type, actor_admin_id)
            VALUES
                (:id, :payment_id, 'payment_confirmed',
                 'awaiting_verification', 'confirmed', NULL, NULL, 'admin',
                 :admin_id)
            """,
            {"id": uuid.uuid4(), "payment_id": payment_id, "admin_id": ids["admin"]},
        ),
        (
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, old_status, new_status,
                 old_amount, new_amount, actor_type, actor_admin_id, reason)
            VALUES
                (:id, :payment_id, 'payment_voided',
                 'awaiting_verification', 'voided', NULL, NULL, 'admin',
                 :admin_id, 'duplicate')
            """,
            {"id": uuid.uuid4(), "payment_id": payment_id, "admin_id": ids["admin"]},
        ),
    ]
    _execute_many(url, base_valid)
    assert _scalar(
        url,
        "SELECT count(*) FROM payment_history WHERE payment_id = :id",
        {"id": payment_id},
    ) == 5

    invalid_statements = [
        (
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, new_status, new_amount,
                 actor_type, actor_admin_id)
            VALUES (:id, :payment_id, '   ', 'awaiting_verification', 100.00,
                    'admin', :admin_id)
            """,
            "ck_payment_history_event_type_not_empty",
        ),
        (
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, old_status, new_status,
                 old_amount, new_amount, actor_type, actor_admin_id)
            VALUES (:id, :payment_id, 'payment_created', NULL, 'confirmed',
                    NULL, 100.00, 'admin', :admin_id)
            """,
            "ck_payment_history_created_event",
        ),
        (
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, old_status, new_status,
                 old_amount, new_amount, actor_type)
            VALUES (:id, :payment_id, 'payment_created', NULL,
                    'awaiting_verification', NULL, 100.00, NULL)
            """,
            "ck_payment_history_created_event",
        ),
        (
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, old_status, new_status,
                 old_amount, new_amount, actor_type, actor_client_id)
            VALUES (:id, :payment_id, 'payment_amount_changed',
                    'awaiting_verification', 'awaiting_verification',
                    100.00, 120.00, 'client', :client_id)
            """,
            "ck_payment_history_amount_change_event",
        ),
        (
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, old_status, new_status,
                 old_amount, new_amount, actor_type, actor_admin_id)
            VALUES (:id, :payment_id, 'payment_confirmed', 'confirmed',
                    'confirmed', NULL, NULL, 'admin', :admin_id)
            """,
            "ck_payment_history_confirmed_event",
        ),
        (
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, old_status, new_status,
                 old_amount, new_amount, actor_type, actor_admin_id, reason)
            VALUES (:id, :payment_id, 'payment_voided',
                    'awaiting_verification', 'voided', NULL, NULL, 'admin',
                    :admin_id, NULL)
            """,
            "ck_payment_history_void_reason",
        ),
        (
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, old_status, new_status,
                 old_amount, new_amount, actor_type, actor_client_id,
                 actor_admin_id)
            VALUES (:id, :payment_id, 'payment_confirmed',
                    'awaiting_verification', 'confirmed', NULL, NULL, 'admin',
                    :client_id, :admin_id)
            """,
            "ck_payment_history_actor_links",
        ),
    ]
    for statement, expected_constraint in invalid_statements:
        exc = _expect_integrity_error(
            url,
            statement,
            {
                "id": uuid.uuid4(),
                "payment_id": payment_id,
                "admin_id": ids["admin"],
                "client_id": ids["client"],
            },
        )
        assert expected_constraint in str(exc)

    exc = _expect_integrity_error(
        url,
        "UPDATE payment_history SET reason = 'edited' "
        "WHERE payment_id = :id",
        {"id": payment_id},
    )
    assert "append-only" in str(exc)
    exc = _expect_integrity_error(
        url,
        "DELETE FROM payment_history WHERE payment_id = :id",
        {"id": payment_id},
    )
    assert "append-only" in str(exc)
    exc = _expect_integrity_error(url, "TRUNCATE TABLE payment_history CASCADE")
    assert "cannot be truncated" in str(exc)
    assert _scalar(
        url,
        "SELECT count(*) FROM payment_history WHERE payment_id = :id",
        {"id": payment_id},
    ) == 5


def test_payment_refund_transitions_limit_immutability_and_guards(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0006")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids)
    payment_id = _insert_payment(url, ids, request_id, amount="100.00")
    awaiting_payment_id = _insert_payment(
        url,
        ids,
        request_id,
        amount="50.00",
    )
    _confirm_payment(url, ids, payment_id)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO payment_refunds
            (id, payment_id, amount, status, created_by_admin_id)
        VALUES (:id, :payment_id, 10.00, 'pending', :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "payment_id": awaiting_payment_id,
            "admin_id": ids["admin"],
        },
    )
    assert "payment refunds require a confirmed payment" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO payment_refunds
            (id, payment_id, amount, status, created_by_admin_id,
             completed_by_admin_id, completed_at)
        VALUES
            (:id, :payment_id, 10.00, 'completed', :admin_id, :admin_id, now())
        """,
        {
            "id": uuid.uuid4(),
            "payment_id": payment_id,
            "admin_id": ids["admin"],
        },
    )
    assert "new payment refund must start in pending" in str(exc)

    refund_id = _insert_refund(
        url,
        payment_id,
        ids["admin"],
        amount="60.00",
        reason="client request",
    )
    assert _fetchall(
        url,
        """
        SELECT status, amount, reason, created_by_admin_id,
               completed_at, cancelled_at, cancel_reason
        FROM payment_refunds
        WHERE id = :id
        """,
        {"id": refund_id},
    )[0][0:2] == ("pending", __import__("decimal").Decimal("60.00"))

    for statement, expected in (
        (
            "UPDATE payment_refunds SET amount = 61.00 WHERE id = :id",
            "identity, amount, creator and created_at are immutable",
        ),
        (
            "UPDATE payment_refunds SET payment_id = :other WHERE id = :id",
            "identity, amount, creator and created_at are immutable",
        ),
        (
            "UPDATE payment_refunds SET reason = 'changed' WHERE id = :id",
            "identity, amount, creator and created_at are immutable",
        ),
        (
            "UPDATE payment_refunds SET created_by_admin_id = :admin2 "
            "WHERE id = :id",
            "identity, amount, creator and created_at are immutable",
        ),
    ):
        params = {"id": refund_id, "other": awaiting_payment_id, "admin2": ids["admin2"]}
        exc = _expect_integrity_error(url, statement, params)
        assert expected in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        UPDATE payment_refunds
        SET completed_by_admin_id = :admin_id, completed_at = now()
        WHERE id = :id
        """,
        {"id": refund_id, "admin_id": ids["admin"]},
    )
    assert "payment_refund finalization fields require a status transition" in str(exc)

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

    exc = _expect_integrity_error(
        url,
        "UPDATE payment_refunds SET reason = 'changed' WHERE id = :id",
        {"id": refund_id},
    )
    assert "completed or cancelled payment refund is immutable" in str(exc)
    exc = _expect_integrity_error(
        url,
        "DELETE FROM payment_refunds WHERE id = :id",
        {"id": refund_id},
    )
    assert "cannot be deleted" in str(exc)
    exc = _expect_integrity_error(url, "TRUNCATE TABLE payment_refunds CASCADE")
    assert "cannot be truncated" in str(exc)

    # 60.00 completed already; 40.00 pending fits exactly, 0.01 more does not.
    pending_id = _insert_refund(url, payment_id, ids["admin"], amount="40.00")
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO payment_refunds
            (id, payment_id, amount, status, created_by_admin_id)
        VALUES (:id, :payment_id, 0.01, 'pending', :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "payment_id": payment_id,
            "admin_id": ids["admin"],
        },
    )
    assert "total pending and completed refunds exceed payment amount" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        UPDATE payment_refunds
        SET status = 'cancelled',
            cancelled_by_admin_id = :admin_id,
            cancelled_at = now(),
            cancel_reason = NULL
        WHERE id = :id
        """,
        {"id": pending_id, "admin_id": ids["admin"]},
    )
    assert "ck_payment_refunds_status_fields" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        UPDATE payment_refunds
        SET status = 'cancelled',
            cancelled_by_admin_id = :admin_id,
            cancelled_at = now(),
            cancel_reason = '  '
        WHERE id = :id
        """,
        {"id": pending_id, "admin_id": ids["admin"]},
    )
    assert "ck_payment_refunds_status_fields" in str(exc)

    _execute(
        url,
        """
        UPDATE payment_refunds
        SET status = 'cancelled',
            cancelled_by_admin_id = :admin_id,
            cancelled_at = now(),
            cancel_reason = 'cancelled by client'
        WHERE id = :id
        """,
        {"id": pending_id, "admin_id": ids["admin"]},
    )
    exc = _expect_integrity_error(
        url,
        "UPDATE payment_refunds SET cancel_reason = 'changed' WHERE id = :id",
        {"id": pending_id},
    )
    assert "completed or cancelled payment refund is immutable" in str(exc)

    # Cancellation releases the amount for a new refund.
    retry_id = _insert_refund(url, payment_id, ids["admin"], amount="40.00")
    total = _scalar(
        url,
        """
        SELECT COALESCE(SUM(amount), 0)
        FROM payment_refunds
        WHERE payment_id = :id AND status IN ('pending', 'completed')
        """,
        {"id": payment_id},
    )
    assert str(total) == "100.00"
    assert _scalar(
        url,
        "SELECT count(*) FROM payment_refund_history WHERE refund_id IN (:a, :b)",
        {"a": refund_id, "b": pending_id},
    ) == 0
    assert _scalar(
        url,
        "SELECT count(*) FROM payment_refunds WHERE payment_id = :id",
        {"id": payment_id},
    ) == 3
    assert retry_id != pending_id


def test_payment_refund_history_matrix_and_append_only_guards(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0006")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids)
    payment_id = _insert_payment(url, ids, request_id, amount="100.00")
    _confirm_payment(url, ids, payment_id)
    refund_id = _insert_refund(url, payment_id, ids["admin"], amount="60.00")

    valid = [
        (
            """
            INSERT INTO payment_refund_history
                (id, refund_id, event_type, old_status, new_status, amount,
                 changed_by_admin_id, reason)
            VALUES
                (:id, :refund_id, 'refund_created', NULL, 'pending', 60.00,
                 :admin_id, NULL)
            """,
            {"id": uuid.uuid4(), "refund_id": refund_id, "admin_id": ids["admin"]},
        ),
        (
            """
            INSERT INTO payment_refund_history
                (id, refund_id, event_type, old_status, new_status, amount,
                 changed_by_admin_id, reason)
            VALUES
                (:id, :refund_id, 'refund_completed', 'pending', 'completed',
                 NULL, :admin_id, NULL)
            """,
            {"id": uuid.uuid4(), "refund_id": refund_id, "admin_id": ids["admin"]},
        ),
        (
            """
            INSERT INTO payment_refund_history
                (id, refund_id, event_type, old_status, new_status, amount,
                 changed_by_admin_id, reason)
            VALUES
                (:id, :refund_id, 'refund_cancelled', 'pending', 'cancelled',
                 NULL, :admin_id, 'cancelled by client')
            """,
            {"id": uuid.uuid4(), "refund_id": refund_id, "admin_id": ids["admin"]},
        ),
    ]
    _execute_many(url, valid)
    assert _scalar(
        url,
        "SELECT count(*) FROM payment_refund_history WHERE refund_id = :id",
        {"id": refund_id},
    ) == 3

    invalid_statements = [
        (
            """
            INSERT INTO payment_refund_history
                (id, refund_id, event_type, new_status, amount,
                 changed_by_admin_id)
            VALUES (:id, :refund_id, ' ', 'pending', 60.00, :admin_id)
            """,
            "ck_payment_refund_history_event_type_not_empty",
        ),
        (
            """
            INSERT INTO payment_refund_history
                (id, refund_id, event_type, old_status, new_status, amount,
                 changed_by_admin_id)
            VALUES (:id, :refund_id, 'refund_created', NULL, 'completed',
                    60.00, :admin_id)
            """,
            "ck_payment_refund_history_created_event",
        ),
        (
            """
            INSERT INTO payment_refund_history
                (id, refund_id, event_type, old_status, new_status,
                 changed_by_admin_id)
            VALUES (:id, :refund_id, 'refund_completed', 'completed',
                    'completed', :admin_id)
            """,
            "ck_payment_refund_history_completed_event",
        ),
        (
            """
            INSERT INTO payment_refund_history
                (id, refund_id, event_type, old_status, new_status,
                 changed_by_admin_id, reason)
            VALUES (:id, :refund_id, 'refund_cancelled', 'pending',
                    'cancelled', :admin_id, NULL)
            """,
            "ck_payment_refund_history_cancelled_event",
        ),
        (
            """
            INSERT INTO payment_refund_history
                (id, refund_id, event_type, old_status, new_status,
                 changed_by_admin_id, reason)
            VALUES (:id, :refund_id, 'refund_cancelled', 'pending',
                    'cancelled', :admin_id, '   ')
            """,
            "ck_payment_refund_history_cancelled_event",
        ),
        (
            """
            INSERT INTO payment_refund_history
                (id, refund_id, event_type, old_status, new_status,
                 changed_by_admin_id)
            VALUES (:id, :refund_id, 'custom_event', 'bad', 'pending', :admin_id)
            """,
            "ck_payment_refund_history_old_status",
        ),
        (
            """
            INSERT INTO payment_refund_history
                (id, refund_id, event_type, old_status, new_status,
                 changed_by_admin_id)
            VALUES (:id, :refund_id, 'custom_event', 'pending', 'bad', :admin_id)
            """,
            "ck_payment_refund_history_new_status",
        ),
    ]
    for statement, expected_constraint in invalid_statements:
        exc = _expect_integrity_error(
            url,
            statement,
            {
                "id": uuid.uuid4(),
                "refund_id": refund_id,
                "admin_id": ids["admin"],
            },
        )
        assert expected_constraint in str(exc)

    exc = _expect_integrity_error(
        url,
        "UPDATE payment_refund_history SET reason = 'edited' "
        "WHERE refund_id = :id",
        {"id": refund_id},
    )
    assert "append-only" in str(exc)
    exc = _expect_integrity_error(
        url,
        "DELETE FROM payment_refund_history WHERE refund_id = :id",
        {"id": refund_id},
    )
    assert "append-only" in str(exc)
    exc = _expect_integrity_error(
        url,
        "TRUNCATE TABLE payment_refund_history CASCADE",
    )
    assert "cannot be truncated" in str(exc)
    assert _scalar(
        url,
        "SELECT count(*) FROM payment_refund_history WHERE refund_id = :id",
        {"id": refund_id},
    ) == 3


def test_request_finance_history_checks_and_append_only_guards(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0006")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids, total_amount="1000.00")

    _execute_many(
        url,
        [
            (
                """
                INSERT INTO request_finance_history
                    (id, request_id, event_type, old_total_amount,
                     old_prepayment_required, old_prepayment_amount,
                     new_total_amount, new_prepayment_required,
                     new_prepayment_amount, changed_by_admin_id, comment)
                VALUES
                    (:id, :request_id, 'finance_conditions_initialized',
                     NULL, NULL, NULL, 1000.00, true, 300.00, :admin_id,
                     'initial')
                """,
                {
                    "id": uuid.uuid4(),
                    "request_id": request_id,
                    "admin_id": ids["admin"],
                },
            ),
            (
                """
                INSERT INTO request_finance_history
                    (id, request_id, event_type, old_total_amount,
                     old_prepayment_required, old_prepayment_amount,
                     new_total_amount, new_prepayment_required,
                     new_prepayment_amount, changed_by_admin_id)
                VALUES
                    (:id, :request_id, 'finance_conditions_changed',
                     1000.00, true, 300.00, 900.00, true, 200.00,
                     :admin_id)
                """,
                {
                    "id": uuid.uuid4(),
                    "request_id": request_id,
                    "admin_id": ids["admin"],
                },
            ),
            (
                """
                INSERT INTO request_finance_history
                    (id, request_id, event_type, changed_by_admin_id)
                VALUES
                    (:id, :request_id, 'custom_free_form_event', :admin_id)
                """,
                {
                    "id": uuid.uuid4(),
                    "request_id": request_id,
                    "admin_id": ids["admin"],
                },
            ),
        ],
    )
    assert _scalar(
        url,
        "SELECT count(*) FROM request_finance_history WHERE request_id = :id",
        {"id": request_id},
    ) == 3

    for value in ("", "   "):
        exc = _expect_integrity_error(
            url,
            """
            INSERT INTO request_finance_history
                (id, request_id, event_type, changed_by_admin_id)
            VALUES (:id, :request_id, :event_type, :admin_id)
            """,
            {
                "id": uuid.uuid4(),
                "request_id": request_id,
                "event_type": value,
                "admin_id": ids["admin"],
            },
        )
        assert "ck_request_finance_history_event_type_not_empty" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO request_finance_history
            (id, request_id, event_type, changed_by_admin_id)
        VALUES (:id, :request_id, 'finance_conditions_changed', NULL)
        """,
        {"id": uuid.uuid4(), "request_id": request_id},
    )
    assert "changed_by_admin_id" in str(exc).lower()

    exc = _expect_integrity_error(
        url,
        "UPDATE request_finance_history SET comment = 'edited' "
        "WHERE request_id = :id",
        {"id": request_id},
    )
    assert "append-only" in str(exc)
    exc = _expect_integrity_error(
        url,
        "DELETE FROM request_finance_history WHERE request_id = :id",
        {"id": request_id},
    )
    assert "append-only" in str(exc)
    exc = _expect_integrity_error(
        url,
        "TRUNCATE TABLE request_finance_history CASCADE",
    )
    assert "cannot be truncated" in str(exc)
    assert _scalar(
        url,
        "SELECT count(*) FROM request_finance_history WHERE request_id = :id",
        {"id": request_id},
    ) == 3


def _expect_downgrade_refused(
    url: URL,
    downgrade_database,
    expected_message: str,
) -> None:
    with pytest.raises((CommandError, SQLAlchemyError)) as exc_info:
        downgrade_database(url, "0005")
    assert expected_message in _exception_chain_text(exc_info.value)


def _assert_at_0006_with_tables(url: URL) -> None:
    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0006"
    for table in PHASE6_TABLES:
        assert _scalar(url, f"SELECT to_regclass('public.{table}')") is not None


def test_downgrade_0006_refuses_with_null_total_amount(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0006")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids, total_amount=None)

    _expect_downgrade_refused(
        url,
        downgrade_database,
        "request(s) have total_amount IS NULL",
    )

    _assert_at_0006_with_tables(url)
    assert _scalar(
        url,
        "SELECT count(*) FROM requests WHERE id = :id AND total_amount IS NULL",
        {"id": request_id},
    ) == 1


def test_downgrade_0006_refuses_request_without_request_finance(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0006")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids, total_amount="100.00")

    _expect_downgrade_refused(
        url,
        downgrade_database,
        "request(s) have total_amount without request_finance",
    )

    _assert_at_0006_with_tables(url)
    assert _scalar(
        url,
        "SELECT count(*) FROM requests WHERE id = :id",
        {"id": request_id},
    ) == 1


def _populate_table_for_downgrade_guard(
    url: URL,
    ids: dict[str, uuid.UUID],
    table_name: str,
) -> None:
    request_id = _insert_request(url, ids, total_amount="100.00")
    _insert_request_finance(url, request_id)
    if table_name == "request_finance_history":
        _execute(
            url,
            """
            INSERT INTO request_finance_history
                (id, request_id, event_type, changed_by_admin_id)
            VALUES (:id, :request_id, 'finance_conditions_changed', :admin_id)
            """,
            {
                "id": uuid.uuid4(),
                "request_id": request_id,
                "admin_id": ids["admin"],
            },
        )
    elif table_name == "payments":
        _insert_payment(url, ids, request_id, amount="100.00")
    elif table_name == "payment_history":
        payment_id = _insert_payment(url, ids, request_id, amount="100.00")
        _execute(
            url,
            """
            INSERT INTO payment_history
                (id, payment_id, event_type, old_status, new_status,
                 old_amount, new_amount, actor_type, actor_admin_id)
            VALUES
                (:id, :payment_id, 'payment_created', NULL,
                 'awaiting_verification', NULL, 100.00, 'admin', :admin_id)
            """,
            {
                "id": uuid.uuid4(),
                "payment_id": payment_id,
                "admin_id": ids["admin"],
            },
        )
    elif table_name == "payment_refunds":
        payment_id = _insert_payment(url, ids, request_id, amount="100.00")
        _confirm_payment(url, ids, payment_id)
        _insert_refund(url, payment_id, ids["admin"], amount="10.00")
    elif table_name == "payment_refund_history":
        payment_id = _insert_payment(url, ids, request_id, amount="100.00")
        _confirm_payment(url, ids, payment_id)
        refund_id = _insert_refund(url, payment_id, ids["admin"], amount="10.00")
        _execute(
            url,
            """
            INSERT INTO payment_refund_history
                (id, refund_id, event_type, old_status, new_status, amount,
                 changed_by_admin_id)
            VALUES
                (:id, :refund_id, 'refund_created', NULL, 'pending', 10.00,
                 :admin_id)
            """,
            {
                "id": uuid.uuid4(),
                "refund_id": refund_id,
                "admin_id": ids["admin"],
            },
        )
    else:
        raise AssertionError(f"Unexpected table: {table_name}")


@pytest.mark.parametrize("table_name", sorted(PHASE6_TABLES))
def test_downgrade_0006_refuses_non_empty_new_table(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
    table_name: str,
) -> None:
    upgrade_database(fresh_database_url, "0006")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    _populate_table_for_downgrade_guard(url, ids, table_name)

    before = _scalar(url, f"SELECT count(*) FROM {table_name}")
    assert before == 1

    _expect_downgrade_refused(
        url,
        downgrade_database,
        f"{table_name} is not empty",
    )

    _assert_at_0006_with_tables(url)
    assert _scalar(url, f"SELECT count(*) FROM {table_name}") == 1
    assert _scalar(
        url,
        "SELECT count(*) FROM requests WHERE total_amount = 100.00",
    ) == 1


def test_downgrade_0006_to_0005_succeeds_on_empty_database_and_reupgrade(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0006")
    url = fresh_database_url

    downgrade_database(url, "0005")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0005"
    for table in PHASE6_TABLES:
        assert _scalar(url, f"SELECT to_regclass('public.{table}')") is None
    for function in FINANCIAL_FUNCTIONS:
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
        "SELECT count(*) FROM pg_trigger t "
        "JOIN pg_class c ON c.oid = t.tgrelid "
        "WHERE NOT t.tgisinternal "
        "AND t.tgname = 'trg_requests_total_amount_guard' "
        "AND c.relname = 'requests'",
    ) == 0
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'requests' "
            "AND column_name = 'total_amount'",
        )
        == 0
    )
    assert (
        _scalar(
            url,
            "SELECT is_nullable FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'request_finance' "
            "AND column_name = 'total_amount'",
        )
        == "NO"
    )
    constraints = {
        row[0]
        for row in _fetchall(
            url,
            "SELECT conname FROM pg_constraint "
            "WHERE conname IN ("
            "'ck_request_finance_total_amount_non_negative', "
            "'ck_request_finance_prepayment_range', "
            "'ck_request_finance_prepayment_amount_non_negative', "
            "'ck_requests_total_amount_non_negative')",
        )
    }
    assert constraints == {
        "ck_request_finance_total_amount_non_negative",
        "ck_request_finance_prepayment_range",
    }

    upgrade_database(url, "0006")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0006"
    for table in PHASE6_TABLES:
        assert _scalar(url, f"SELECT to_regclass('public.{table}')") is not None
        assert _scalar(url, f"SELECT count(*) FROM {table}") == 0
    for function in FINANCIAL_FUNCTIONS:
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
            "SELECT is_nullable FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'requests' "
            "AND column_name = 'total_amount'",
        )
        == "YES"
    )
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM information_schema.columns "
            "WHERE table_schema = 'public' AND table_name = 'request_finance' "
            "AND column_name = 'total_amount'",
        )
        == 0
    )


def test_downgrade_0006_to_0005_roundtrips_consistent_request_data(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0006")
    url = fresh_database_url
    ids = _seed_dependencies(url)
    request_id = _insert_request(url, ids, total_amount="1500.25")
    _insert_request_finance(
        url,
        request_id,
        prepayment_required=True,
        prepayment_amount="300.10",
    )

    downgrade_database(url, "0005")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0005"
    row = _fetchall(
        url,
        """
        SELECT total_amount, prepayment_required, prepayment_amount
        FROM request_finance
        WHERE request_id = :id
        """,
        {"id": request_id},
    )[0]
    assert str(row[0]) == "1500.25"
    assert row[1] is True
    assert str(row[2]) == "300.10"

    upgrade_database(url, "0006")

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0006"
    restored = _fetchall(
        url,
        """
        SELECT r.total_amount, rf.prepayment_required, rf.prepayment_amount
        FROM requests r
        JOIN request_finance rf ON rf.request_id = r.id
        WHERE r.id = :id
        """,
        {"id": request_id},
    )[0]
    assert str(restored[0]) == "1500.25"
    assert restored[1] is True
    assert str(restored[2]) == "300.10"
    assert _scalar(
        url,
        "SELECT count(*) FROM request_finance_history",
    ) == 0
