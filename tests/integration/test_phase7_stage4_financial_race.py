"""Stage 4 race tests for financial concurrency under D-088 rules."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration


def _sqlstate(exc: BaseException) -> str | None:
    current: BaseException | None = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        state = getattr(current, "sqlstate", None)
        if state is not None:
            return str(state)
        current = getattr(current, "orig", None) or getattr(
            current,
            "__cause__",
            None,
        )
    return None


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


def _scalar(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> object:
    rows = _fetchall(url, statement, params)
    assert len(rows) == 1 and len(rows[0]) == 1
    return rows[0][0]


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


def _seed_request_with_payment(
    url: URL,
    *,
    payment_status: str,
    amount: str,
    total_amount: str | None = None,
) -> dict[str, uuid.UUID]:
    ids = {
        "location": uuid.uuid4(),
        "source": uuid.uuid4(),
        "client": uuid.uuid4(),
        "admin": uuid.uuid4(),
        "request": uuid.uuid4(),
        "payment": uuid.uuid4(),
    }
    _execute(
        url,
        "INSERT INTO locations (id, code, name, address_line, timezone) "
        "VALUES (:id, 'stage4_fin_location', 'Stage 4 race location', "
        "'Address', 'Europe/Moscow')",
        {"id": ids["location"]},
    )
    _execute(
        url,
        "INSERT INTO sources (id, code, title) "
        "VALUES (:id, 'stage4_fin_source', 'Stage 4 race source')",
        {"id": ids["source"]},
    )
    _execute(
        url,
        "INSERT INTO clients (id, first_name) "
        "VALUES (:id, 'Stage 4 Race Client')",
        {"id": ids["client"]},
    )
    _execute(
        url,
        """
        INSERT INTO admin_users (id, login, password_hash, role)
        VALUES (:id, 'stage4_fin_admin', 'hash', 'admin')
        """,
        {"id": ids["admin"]},
    )
    _execute(
        url,
        """
        INSERT INTO requests
            (id, public_no, direction, source_id, client_id, location_id,
             status, total_amount)
        VALUES
            (:id, '2027-910001', 'service', :source_id, :client_id,
             :location_id, 'new', CAST(CAST(:total_amount AS text) AS numeric))
        """,
        {
            "id": ids["request"],
            "source_id": ids["source"],
            "client_id": ids["client"],
            "location_id": ids["location"],
            "total_amount": total_amount,
        },
    )
    _execute(
        url,
        """
        INSERT INTO payments
            (id, request_id, amount, status, created_by_type,
             created_by_admin_id)
        VALUES
            (:id, :request_id, CAST(CAST(:amount AS text) AS numeric),
             'awaiting_verification', 'admin', :admin_id)
        """,
        {
            "id": ids["payment"],
            "request_id": ids["request"],
            "amount": amount,
            "admin_id": ids["admin"],
        },
    )
    if payment_status == "confirmed":
        _execute(
            url,
            """
            UPDATE payments
            SET status = 'confirmed',
                confirmed_by_admin_id = :admin_id,
                confirmed_at = now()
            WHERE id = :id
            """,
            {"id": ids["payment"], "admin_id": ids["admin"]},
        )
    elif payment_status != "awaiting_verification":
        raise AssertionError(f"Unsupported payment status: {payment_status}")
    return ids


async def _wait_for_ungranted_lock(url: URL, timeout: float = 10.0) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        while True:
            async with engine.connect() as connection:
                waiting = await connection.scalar(
                    text("SELECT count(*) FROM pg_locks WHERE NOT granted")
                )
            if waiting:
                return
            if loop.time() >= deadline:
                raise AssertionError(
                    "expected the second transaction to wait for a lock"
                )
            await asyncio.sleep(0.02)
    finally:
        await engine.dispose()


async def _run_ordered_pair(
    url: URL,
    first_statement: tuple[str, dict[str, object]],
    second_statement: tuple[str, dict[str, object]],
) -> tuple[tuple[str, str | None, str | None], tuple[str, str | None, str | None]]:
    release_first = asyncio.Event()
    first_executed = asyncio.Event()

    async def run_first() -> tuple[str, str | None, str | None]:
        engine = create_async_engine(
            url,
            poolclass=NullPool,
            isolation_level="READ COMMITTED",
        )
        try:
            try:
                async with engine.begin() as connection:
                    await connection.execute(
                        text(first_statement[0]),
                        first_statement[1],
                    )
                    first_executed.set()
                    await asyncio.wait_for(release_first.wait(), timeout=10)
                return ("ok", None, None)
            except SQLAlchemyError as exc:
                return ("error", _sqlstate(exc), str(exc))
        finally:
            await engine.dispose()

    async def run_second() -> tuple[str, str | None, str | None]:
        await asyncio.wait_for(first_executed.wait(), timeout=10)
        engine = create_async_engine(
            url,
            poolclass=NullPool,
            isolation_level="READ COMMITTED",
        )
        try:
            try:
                async with engine.begin() as connection:
                    await connection.execute(
                        text(second_statement[0]),
                        second_statement[1],
                    )
                return ("ok", None, None)
            except SQLAlchemyError as exc:
                return ("error", _sqlstate(exc), str(exc))
        finally:
            await engine.dispose()

    first_task = asyncio.create_task(run_first())
    second_task: asyncio.Task | None = None
    ready_wait = asyncio.create_task(first_executed.wait())
    try:
        done, _ = await asyncio.wait(
            {ready_wait, first_task},
            timeout=10,
            return_when=asyncio.FIRST_COMPLETED,
        )
        if not done:
            raise AssertionError("first transaction did not execute")
        if first_task in done:
            first_result = first_task.result()
            raise AssertionError(
                f"first transaction failed before release: {first_result}"
            )
        second_task = asyncio.create_task(run_second())
        await _wait_for_ungranted_lock(url)
        release_first.set()
        first_result = await asyncio.wait_for(first_task, timeout=10)
        second_result = await asyncio.wait_for(second_task, timeout=10)
        return first_result, second_result
    finally:
        release_first.set()
        tasks: list[asyncio.Task] = [first_task, ready_wait]
        if second_task is not None:
            tasks.append(second_task)
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


def _summary_row(url: URL, request_id: uuid.UUID) -> dict[str, str | None]:
    rows = _fetchall(
        url,
        """
        SELECT total_amount, confirmed_amount, awaiting_amount, voided_amount,
               completed_refund_amount, pending_refund_amount,
               cancelled_refund_amount, net_paid_amount, remaining_amount,
               overpaid_amount, available_refund_amount, aggregate_status
        FROM request_payment_summary
        WHERE request_id = :request_id
        """,
        {"request_id": request_id},
    )
    assert len(rows) == 1
    columns = (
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
    )
    return {
        column: (None if value is None else str(value))
        for column, value in zip(columns, rows[0], strict=True)
    }


@pytest.mark.parametrize(
    ("first_amount", "other_amount", "available"),
    [
        ("12000.00", "13000.00", "8000.00"),
        ("13000.00", "12000.00", "7000.00"),
    ],
)
def test_stage4_conflicting_refunds_on_20000_payment_reject_second(
    fresh_database_url: URL,
    upgrade_database,
    first_amount: str,
    other_amount: str,
    available: str,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_with_payment(
        url,
        payment_status="confirmed",
        amount="20000.00",
        total_amount="20000.00",
    )

    refund_statement = (
        """
        INSERT INTO payment_refunds
            (id, payment_id, amount, status, created_by_admin_id)
        VALUES
            (:id, :payment_id,
             CAST(CAST(:amount AS text) AS numeric),
             'pending', :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "payment_id": ids["payment"],
            "amount": first_amount,
            "admin_id": ids["admin"],
        },
    )
    other_statement = (
        refund_statement[0],
        {
            **refund_statement[1],
            "id": uuid.uuid4(),
            "amount": other_amount,
        },
    )

    async def scenario() -> None:
        first, second = await _run_ordered_pair(
            url,
            refund_statement,
            other_statement,
        )
        assert first[:2] == ("ok", None)
        assert second[0] == "error"
        assert second[1] == "23514"
        assert second[1] not in {"40P01", "40001"}
        assert "total pending and completed refunds exceed payment amount" in (
            second[2] or ""
        )

    asyncio.run(scenario())

    refunds = _fetchall(
        url,
        """
        SELECT status, amount
        FROM payment_refunds
        WHERE payment_id = :payment_id
        """,
        {"payment_id": ids["payment"]},
    )
    assert len(refunds) == 1
    assert refunds[0][0] == "pending"
    assert str(refunds[0][1]) == first_amount

    total = _scalar(
        url,
        """
        SELECT COALESCE(SUM(amount), 0)
        FROM payment_refunds
        WHERE payment_id = :payment_id
          AND status IN ('pending', 'completed')
        """,
        {"payment_id": ids["payment"]},
    )
    assert str(total) == first_amount

    summary = _summary_row(url, ids["request"])
    assert summary["total_amount"] == "20000.00"
    assert summary["confirmed_amount"] == "20000.00"
    assert summary["completed_refund_amount"] == "0.00"
    assert summary["pending_refund_amount"] == first_amount
    assert summary["net_paid_amount"] == "20000.00"
    assert summary["available_refund_amount"] == available
    assert summary["remaining_amount"] == "0.00"
    assert summary["aggregate_status"] == "paid"


@pytest.mark.parametrize("first_action", ["completed", "cancelled"])
def test_stage4_concurrent_refund_finalization_is_terminal(
    fresh_database_url: URL,
    upgrade_database,
    first_action: str,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_with_payment(
        url,
        payment_status="confirmed",
        amount="20000.00",
        total_amount="20000.00",
    )
    refund_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO payment_refunds
            (id, payment_id, amount, status, created_by_admin_id)
        VALUES
            (:id, :payment_id, 12000.00, 'pending', :admin_id)
        """,
        {
            "id": refund_id,
            "payment_id": ids["payment"],
            "admin_id": ids["admin"],
        },
    )
    complete_statement = (
        """
        UPDATE payment_refunds
        SET status = 'completed',
            completed_by_admin_id = :admin_id,
            completed_at = now()
        WHERE id = :id
        """,
        {"id": refund_id, "admin_id": ids["admin"]},
    )
    cancel_statement = (
        """
        UPDATE payment_refunds
        SET status = 'cancelled',
            cancelled_by_admin_id = :admin_id,
            cancelled_at = now(),
            cancel_reason = 'stage4 race cancel'
        WHERE id = :id
        """,
        {"id": refund_id, "admin_id": ids["admin"]},
    )

    async def scenario() -> None:
        if first_action == "completed":
            first, second = await _run_ordered_pair(
                url,
                complete_statement,
                cancel_statement,
            )
        else:
            first, second = await _run_ordered_pair(
                url,
                cancel_statement,
                complete_statement,
            )
        assert first[:2] == ("ok", None)
        assert second[0] == "error"
        assert second[1] == "23514"
        assert second[1] not in {"40P01", "40001"}
        assert "completed or cancelled payment refund is immutable" in (
            second[2] or ""
        )

    asyncio.run(scenario())
    rows = _fetchall(
        url,
        """
        SELECT status, completed_at IS NOT NULL, cancelled_at IS NOT NULL
        FROM payment_refunds
        WHERE id = :id
        """,
        {"id": refund_id},
    )
    assert rows == [
        (
            first_action,
            first_action == "completed",
            first_action == "cancelled",
        )
    ]
    summary = _summary_row(url, ids["request"])
    assert summary["pending_refund_amount"] == "0.00"
    if first_action == "completed":
        assert summary["completed_refund_amount"] == "12000.00"
        assert summary["cancelled_refund_amount"] == "0.00"
        assert summary["net_paid_amount"] == "8000.00"
        assert summary["available_refund_amount"] == "8000.00"
    else:
        assert summary["completed_refund_amount"] == "0.00"
        assert summary["cancelled_refund_amount"] == "12000.00"
        assert summary["net_paid_amount"] == "20000.00"
        assert summary["available_refund_amount"] == "20000.00"


def test_stage4_new_refund_after_cancel_sees_released_amount(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_with_payment(
        url,
        payment_status="confirmed",
        amount="20000.00",
        total_amount="20000.00",
    )
    refund_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO payment_refunds
            (id, payment_id, amount, status, created_by_admin_id)
        VALUES
            (:id, :payment_id, 12000.00, 'pending', :admin_id)
        """,
        {
            "id": refund_id,
            "payment_id": ids["payment"],
            "admin_id": ids["admin"],
        },
    )
    cancel_statement = (
        """
        UPDATE payment_refunds
        SET status = 'cancelled',
            cancelled_by_admin_id = :admin_id,
            cancelled_at = now(),
            cancel_reason = 'stage4 release'
        WHERE id = :id
        """,
        {"id": refund_id, "admin_id": ids["admin"]},
    )
    new_refund_statement = (
        """
        INSERT INTO payment_refunds
            (id, payment_id, amount, status, created_by_admin_id)
        VALUES
            (:id, :payment_id, 10000.00, 'pending', :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "payment_id": ids["payment"],
            "admin_id": ids["admin"],
        },
    )

    async def scenario() -> None:
        first, second = await _run_ordered_pair(
            url,
            cancel_statement,
            new_refund_statement,
        )
        assert first[:2] == ("ok", None)
        assert second[:2] == ("ok", None)

    asyncio.run(scenario())
    rows = _fetchall(
        url,
        """
        SELECT status, amount
        FROM payment_refunds
        WHERE payment_id = :payment_id
        ORDER BY created_at, id
        """,
        {"payment_id": ids["payment"]},
    )
    assert {(row[0], str(row[1])) for row in rows} == {
        ("cancelled", "12000.00"),
        ("pending", "10000.00"),
    }
    summary = _summary_row(url, ids["request"])
    assert summary["pending_refund_amount"] == "10000.00"
    assert summary["completed_refund_amount"] == "0.00"
    assert summary["cancelled_refund_amount"] == "12000.00"
    assert summary["available_refund_amount"] == "10000.00"
    assert summary["net_paid_amount"] == "20000.00"


def test_stage4_new_refund_after_completion_still_respects_limit(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_with_payment(
        url,
        payment_status="confirmed",
        amount="20000.00",
        total_amount="20000.00",
    )
    refund_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO payment_refunds
            (id, payment_id, amount, status, created_by_admin_id)
        VALUES
            (:id, :payment_id, 12000.00, 'pending', :admin_id)
        """,
        {
            "id": refund_id,
            "payment_id": ids["payment"],
            "admin_id": ids["admin"],
        },
    )
    complete_statement = (
        """
        UPDATE payment_refunds
        SET status = 'completed',
            completed_by_admin_id = :admin_id,
            completed_at = now()
        WHERE id = :id
        """,
        {"id": refund_id, "admin_id": ids["admin"]},
    )
    new_refund_statement = (
        """
        INSERT INTO payment_refunds
            (id, payment_id, amount, status, created_by_admin_id)
        VALUES
            (:id, :payment_id, 10000.00, 'pending', :admin_id)
        """,
        {
            "id": uuid.uuid4(),
            "payment_id": ids["payment"],
            "admin_id": ids["admin"],
        },
    )

    async def scenario() -> None:
        first, second = await _run_ordered_pair(
            url,
            complete_statement,
            new_refund_statement,
        )
        assert first[:2] == ("ok", None)
        assert second[0] == "error"
        assert second[1] == "23514"
        assert second[1] not in {"40P01", "40001"}
        assert "total pending and completed refunds exceed payment amount" in (
            second[2] or ""
        )

    asyncio.run(scenario())
    rows = _fetchall(
        url,
        """
        SELECT status, amount
        FROM payment_refunds
        WHERE payment_id = :payment_id
        """,
        {"payment_id": ids["payment"]},
    )
    assert rows == [("completed", rows[0][1])]
    assert str(rows[0][1]) == "12000.00"
    summary = _summary_row(url, ids["request"])
    assert summary["completed_refund_amount"] == "12000.00"
    assert summary["pending_refund_amount"] == "0.00"
    assert summary["net_paid_amount"] == "8000.00"
    assert summary["available_refund_amount"] == "8000.00"


@pytest.mark.parametrize("first_action", ["confirmed", "voided"])
def test_stage4_concurrent_payment_confirm_and_void_serialize(
    fresh_database_url: URL,
    upgrade_database,
    first_action: str,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_request_with_payment(
        url,
        payment_status="awaiting_verification",
        amount="100.00",
        total_amount="100.00",
    )
    confirm_statement = (
        """
        UPDATE payments
        SET status = 'confirmed',
            confirmed_by_admin_id = :admin_id,
            confirmed_at = now()
        WHERE id = :id
        """,
        {"id": ids["payment"], "admin_id": ids["admin"]},
    )
    void_statement = (
        """
        UPDATE payments
        SET status = 'voided',
            voided_by_admin_id = :admin_id,
            voided_at = now(),
            void_reason = 'stage4 race void'
        WHERE id = :id
        """,
        {"id": ids["payment"], "admin_id": ids["admin"]},
    )

    async def scenario() -> None:
        if first_action == "confirmed":
            first, second = await _run_ordered_pair(
                url,
                confirm_statement,
                void_statement,
            )
        else:
            first, second = await _run_ordered_pair(
                url,
                void_statement,
                confirm_statement,
            )
        assert first[:2] == ("ok", None)
        assert second[0] == "error"
        assert second[1] == "23514"
        assert second[1] not in {"40P01", "40001"}
        assert "confirmed or voided payment is immutable" in (
            second[2] or ""
        )

    asyncio.run(scenario())
    rows = _fetchall(
        url,
        """
        SELECT status, confirmed_at IS NOT NULL, voided_at IS NOT NULL,
               void_reason
        FROM payments
        WHERE id = :id
        """,
        {"id": ids["payment"]},
    )
    assert len(rows) == 1
    if first_action == "confirmed":
        assert rows[0] == ("confirmed", True, False, None)
    else:
        assert rows[0][:3] == ("voided", False, True)
        assert rows[0][3]

    summary = _summary_row(url, ids["request"])
    if first_action == "confirmed":
        assert summary["confirmed_amount"] == "100.00"
        assert summary["voided_amount"] == "0.00"
        assert summary["aggregate_status"] == "paid"
        assert summary["remaining_amount"] == "0.00"
    else:
        assert summary["confirmed_amount"] == "0.00"
        assert summary["voided_amount"] == "100.00"
        assert summary["aggregate_status"] == "unpaid"
        assert summary["remaining_amount"] == "100.00"
    assert _scalar(
        url,
        "SELECT count(*) FROM payment_refunds WHERE payment_id = :id",
        {"id": ids["payment"]},
    ) == 0
    assert _scalar(
        url,
        "SELECT count(*) FROM receipts WHERE request_id = :id",
        {"id": ids["request"]},
    ) == 0
