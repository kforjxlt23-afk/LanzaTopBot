"""Race tests for D-088 Phase 6 Stage 1 refund limits."""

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


async def _seed_confirmed_payment(url: URL) -> dict[str, uuid.UUID]:
    ids = {
        "location": uuid.uuid4(),
        "source": uuid.uuid4(),
        "client": uuid.uuid4(),
        "admin": uuid.uuid4(),
        "request": uuid.uuid4(),
        "payment": uuid.uuid4(),
    }
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    """
                    INSERT INTO locations
                        (id, code, name, address_line, timezone)
                    VALUES (:id, 'race_location', 'Race location', 'Address',
                            'Europe/Moscow')
                    """
                ),
                {"id": ids["location"]},
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO sources (id, code, title)
                    VALUES (:id, 'race_source', 'Race source')
                    """
                ),
                {"id": ids["source"]},
            )
            await connection.execute(
                text(
                    "INSERT INTO clients (id, first_name) "
                    "VALUES (:id, 'Race Client')"
                ),
                {"id": ids["client"]},
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO admin_users (id, login, password_hash, role)
                    VALUES (:id, 'race_admin', 'hash', 'admin')
                    """
                ),
                {"id": ids["admin"]},
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO requests
                        (id, public_no, direction, source_id, client_id,
                         location_id, status, total_amount)
                    VALUES
                        (:id, '2026-900001', 'service', :source_id, :client_id,
                         :location_id, 'new', 100.00)
                    """
                ),
                {
                    "id": ids["request"],
                    "source_id": ids["source"],
                    "client_id": ids["client"],
                    "location_id": ids["location"],
                },
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO payments
                        (id, request_id, amount, status, created_by_type,
                         created_by_admin_id)
                    VALUES
                        (:id, :request_id, 100.00, 'awaiting_verification',
                         'admin', :admin_id)
                    """
                ),
                {
                    "id": ids["payment"],
                    "request_id": ids["request"],
                    "admin_id": ids["admin"],
                },
            )
            await connection.execute(
                text(
                    """
                    UPDATE payments
                    SET status = 'confirmed',
                        confirmed_by_admin_id = :admin_id,
                        confirmed_at = now()
                    WHERE id = :id
                    """
                ),
                {"id": ids["payment"], "admin_id": ids["admin"]},
            )
    finally:
        await engine.dispose()
    return ids


async def _run_concurrent_refunds(
    url: URL,
    ids: dict[str, uuid.UUID],
) -> tuple[list[tuple[str, str | None]], list[tuple]]:
    ready = 0
    ready_event = asyncio.Event()
    go_event = asyncio.Event()
    lock = asyncio.Lock()

    async def attempt(refund_id: uuid.UUID) -> tuple[str, str | None]:
        nonlocal ready
        engine = create_async_engine(
            url,
            poolclass=NullPool,
            isolation_level="READ COMMITTED",
        )
        try:
            try:
                async with engine.begin() as connection:
                    async with lock:
                        ready += 1
                        if ready == 2:
                            ready_event.set()
                    await asyncio.wait_for(ready_event.wait(), timeout=10)
                    go_event.set()
                    await asyncio.wait_for(go_event.wait(), timeout=10)
                    await connection.execute(
                        text(
                            """
                            INSERT INTO payment_refunds
                                (id, payment_id, amount, status,
                                 created_by_admin_id)
                            VALUES
                                (:id, :payment_id, 60.00, 'pending',
                                 :admin_id)
                            """
                        ),
                        {
                            "id": refund_id,
                            "payment_id": ids["payment"],
                            "admin_id": ids["admin"],
                        },
                    )
                return ("ok", None)
            except IntegrityError as exc:
                return ("error", str(exc))
        finally:
            await engine.dispose()

    results = await asyncio.gather(
        attempt(uuid.uuid4()),
        attempt(uuid.uuid4()),
    )

    query_engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with query_engine.connect() as connection:
            rows = await connection.execute(
                text(
                    """
                    SELECT status, amount
                    FROM payment_refunds
                    WHERE payment_id = :payment_id
                    ORDER BY created_at, id
                    """
                ),
                {"payment_id": ids["payment"]},
            )
            refunds = [tuple(row) for row in rows]
    finally:
        await query_engine.dispose()

    return results, refunds


def test_concurrent_refunds_cannot_exceed_confirmed_payment(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    async def scenario() -> None:
        ids = await _seed_confirmed_payment(url)
        results, refunds = await _run_concurrent_refunds(url, ids)

        successes = [result for result in results if result[0] == "ok"]
        failures = [result for result in results if result[0] == "error"]
        assert len(successes) == 1
        assert len(failures) == 1
        assert "total pending and completed refunds exceed payment amount" in (
            failures[0][1] or ""
        )

        assert len(refunds) == 1
        assert refunds[0][0] == "pending"
        assert str(refunds[0][1]) == "60.00"

        sum_engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with sum_engine.connect() as connection:
                stored = await connection.scalar(
                    text(
                        """
                        SELECT COALESCE(SUM(amount), 0)
                        FROM payment_refunds
                        WHERE payment_id = :payment_id
                          AND status IN ('pending', 'completed')
                        """
                    ),
                    {"payment_id": ids["payment"]},
                )
        finally:
            await sum_engine.dispose()
        assert str(stored) == "60.00"
        assert stored <= 100

    asyncio.run(scenario())
