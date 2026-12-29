"""Race tests for D-088 Phase 6 Stage 2 receipts, binding and history."""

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


async def _seed_request_with_payments(
    url: URL,
    *,
    payment_statuses: list[str] | None = None,
) -> dict[str, uuid.UUID | list[uuid.UUID]]:
    ids: dict[str, uuid.UUID | list[uuid.UUID]] = {
        "location": uuid.uuid4(),
        "source": uuid.uuid4(),
        "client": uuid.uuid4(),
        "admin": uuid.uuid4(),
        "request": uuid.uuid4(),
        "payments": [],
    }
    statuses = payment_statuses or []
    payments: list[uuid.UUID] = []
    for status in statuses:
        payments.append(uuid.uuid4())
    ids["payments"] = payments

    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    """
                    INSERT INTO locations
                        (id, code, name, address_line, timezone)
                    VALUES (:id, 'stage2_race_location', 'Race location',
                            'Address', 'Europe/Moscow')
                    """
                ),
                {"id": ids["location"]},
            )
            await connection.execute(
                text(
                    """
                    INSERT INTO sources (id, code, title)
                    VALUES (:id, 'stage2_race_source', 'Race source')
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
                    VALUES (:id, 'stage2_race_admin', 'hash', 'admin')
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
                        (:id, '2026-910001', 'service', :source_id, :client_id,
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
            for payment_id, status in zip(payments, statuses, strict=True):
                await connection.execute(
                    text(
                        """
                        INSERT INTO payments
                            (id, request_id, amount, status, created_by_type,
                             created_by_admin_id)
                        VALUES
                            (:id, :request_id, 100.00,
                             'awaiting_verification', 'admin', :admin_id)
                        """
                    ),
                    {
                        "id": payment_id,
                        "request_id": ids["request"],
                        "admin_id": ids["admin"],
                    },
                )
                if status == "confirmed":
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
                        {"id": payment_id, "admin_id": ids["admin"]},
                    )
                elif status == "waiting":
                    pass
                elif status == "voided":
                    await connection.execute(
                        text(
                            """
                            UPDATE payments
                            SET status = 'voided',
                                voided_by_admin_id = :admin_id,
                                voided_at = now(),
                                void_reason = 'seeded void'
                            WHERE id = :id
                            """
                        ),
                        {"id": payment_id, "admin_id": ids["admin"]},
                    )
                else:
                    raise AssertionError(f"Unsupported status: {status}")
    finally:
        await engine.dispose()
    return ids


async def _seed_receipt_version(
    url: URL,
    ids: dict[str, uuid.UUID | list[uuid.UUID]],
    group_id: uuid.UUID,
    *,
    version_no: int = 1,
    payment_id: uuid.UUID | None = None,
) -> uuid.UUID:
    receipt_id = uuid.uuid4()
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(
                text(
                    """
                    INSERT INTO receipts
                        (id, request_id, payment_id, receipt_group_id,
                         version_no, storage_key, upload_source,
                         uploaded_by_type, uploaded_by_admin_id)
                    VALUES
                        (:id, :request_id, :payment_id, :group_id, :version_no,
                         :storage_key, 'race_upload', 'admin', :admin_id)
                    """
                ),
                {
                    "id": receipt_id,
                    "request_id": ids["request"],
                    "payment_id": payment_id,
                    "group_id": group_id,
                    "version_no": version_no,
                    "storage_key": f"receipts/race/{receipt_id}.webp",
                    "admin_id": ids["admin"],
                },
            )
    finally:
        await engine.dispose()
    return receipt_id


async def _fetchall(url: URL, statement: str, params: dict | None = None) -> list:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            result = await connection.execute(text(statement), params or {})
            return [tuple(row) for row in result]
    finally:
        await engine.dispose()


def _bind_statements(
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


async def _run_bind(
    url: URL,
    statements: list[tuple[str, dict[str, object]]],
) -> tuple[str, str | None]:
    engine = create_async_engine(
        url,
        poolclass=NullPool,
        isolation_level="READ COMMITTED",
    )
    try:
        try:
            async with engine.begin() as connection:
                for statement, params in statements:
                    await connection.execute(text(statement), params)
            return ("ok", None)
        except IntegrityError as exc:
            return ("error", str(exc))
    finally:
        await engine.dispose()


def test_concurrent_upload_of_same_receipt_version_serializes_by_group(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    async def scenario() -> None:
        ids = await _seed_request_with_payments(url, payment_statuses=[])
        group_id = uuid.uuid4()
        await _seed_receipt_version(url, ids, group_id, version_no=1)

        ready = 0
        ready_event = asyncio.Event()
        go_event = asyncio.Event()
        lock = asyncio.Lock()

        async def attempt(storage_key: str) -> tuple[str, str | None]:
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
                                INSERT INTO receipts
                                    (id, request_id, receipt_group_id,
                                     version_no, storage_key, upload_source,
                                     uploaded_by_type, uploaded_by_admin_id)
                                VALUES
                                    (:id, :request_id, :group_id, 2,
                                     :storage_key, 'race_upload', 'admin',
                                     :admin_id)
                                """
                            ),
                            {
                                "id": uuid.uuid4(),
                                "request_id": ids["request"],
                                "group_id": group_id,
                                "storage_key": storage_key,
                                "admin_id": ids["admin"],
                            },
                        )
                    return ("ok", None)
                except IntegrityError as exc:
                    return ("error", str(exc))
            finally:
                await engine.dispose()

        results = await asyncio.gather(
            attempt(f"receipts/race/{uuid.uuid4()}.webp"),
            attempt(f"receipts/race/{uuid.uuid4()}.webp"),
        )
        successes = [r for r in results if r[0] == "ok"]
        failures = [r for r in results if r[0] == "error"]
        assert len(successes) == 1
        assert len(failures) == 1
        assert (
            "must be greater than existing versions" in (failures[0][1] or "")
            or "uq_receipts_receipt_group_id_version_no" in (failures[0][1] or "")
        )

        rows = await _fetchall(
            url,
            """
            SELECT version_no, is_current, replaced_at IS NOT NULL
            FROM receipts
            WHERE receipt_group_id = :group_id
            ORDER BY version_no
            """,
            {"group_id": group_id},
        )
        assert rows == [
            (1, False, True),
            (2, True, False),
        ]

    asyncio.run(scenario())


def test_concurrent_binding_same_group_allows_single_winner(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    async def scenario() -> None:
        ids = await _seed_request_with_payments(
            url,
            payment_statuses=["waiting", "waiting"],
        )
        payments = ids["payments"]
        assert isinstance(payments, list)
        group_id = uuid.uuid4()
        await _seed_receipt_version(url, ids, group_id, version_no=1)
        await _seed_receipt_version(url, ids, group_id, version_no=2)

        ready = 0
        ready_event = asyncio.Event()
        go_event = asyncio.Event()
        lock = asyncio.Lock()

        async def attempt(payment_id: uuid.UUID) -> tuple[str, str | None]:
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
                        for statement, params in _bind_statements(
                            group_id,
                            ids["request"],
                            payment_id,
                        ):
                            await connection.execute(text(statement), params)
                    return ("ok", None)
                except IntegrityError as exc:
                    return ("error", str(exc))
            finally:
                await engine.dispose()

        results = await asyncio.gather(
            attempt(payments[0]),
            attempt(payments[1]),
        )
        successes = [r for r in results if r[0] == "ok"]
        failures = [r for r in results if r[0] == "error"]
        assert len(successes) == 1
        assert len(failures) == 1
        assert (
            "already exists" in (failures[0][1] or "")
            or "only allowed for NULL -> payment_id binding"
            in (failures[0][1] or "")
        )

        rows = await _fetchall(
            url,
            """
            SELECT DISTINCT payment_id
            FROM receipts
            WHERE receipt_group_id = :group_id
            """,
            {"group_id": group_id},
        )
        assert len(rows) == 1
        winner = rows[0][0]
        assert winner in set(payments)
        history = await _fetchall(
            url,
            """
            SELECT request_id, old_payment_id, new_payment_id
            FROM receipt_group_history
            WHERE receipt_group_id = :group_id
            """,
            {"group_id": group_id},
        )
        assert history == [(ids["request"], None, winner)]
        bound_count = await _fetchall(
            url,
            """
            SELECT count(*)
            FROM receipts
            WHERE receipt_group_id = :group_id
              AND payment_id = :payment_id
            """,
            {"group_id": group_id, "payment_id": winner},
        )
        assert bound_count == [(2,)]

    asyncio.run(scenario())


def test_concurrent_binding_of_distinct_groups_to_same_payment_succeeds(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    async def scenario() -> None:
        ids = await _seed_request_with_payments(url, payment_statuses=["waiting"])
        payments = ids["payments"]
        assert isinstance(payments, list)
        payment_id = payments[0]
        groups = [uuid.uuid4(), uuid.uuid4()]
        for group_id in groups:
            await _seed_receipt_version(url, ids, group_id, version_no=1)

        ready = 0
        ready_event = asyncio.Event()
        go_event = asyncio.Event()
        lock = asyncio.Lock()

        async def attempt(group_id: uuid.UUID) -> tuple[str, str | None]:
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
                        for statement, params in _bind_statements(
                            group_id,
                            ids["request"],
                            payment_id,
                        ):
                            await connection.execute(text(statement), params)
                    return ("ok", None)
                except IntegrityError as exc:
                    return ("error", str(exc))
            finally:
                await engine.dispose()

        results = await asyncio.gather(
            attempt(groups[0]),
            attempt(groups[1]),
        )
        assert [r[0] for r in results] == ["ok", "ok"]

        rows = await _fetchall(
            url,
            """
            SELECT receipt_group_id, payment_id
            FROM receipts
            ORDER BY receipt_group_id
            """,
        )
        assert len(rows) == 2
        assert {row[0] for row in rows} == set(groups)
        assert {row[1] for row in rows} == {payment_id}
        assert await _fetchall(
            url,
            "SELECT count(*) FROM receipt_group_history",
        ) == [(2,)]

    asyncio.run(scenario())


def test_void_payment_first_blocks_binding_and_rejects_it(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    async def scenario() -> None:
        ids = await _seed_request_with_payments(url, payment_statuses=["waiting"])
        payments = ids["payments"]
        assert isinstance(payments, list)
        payment_id = payments[0]
        group_id = uuid.uuid4()
        await _seed_receipt_version(url, ids, group_id, version_no=1)

        void_written = asyncio.Event()
        release_void = asyncio.Event()

        async def void_payment() -> tuple[str, str | None]:
            engine = create_async_engine(
                url,
                poolclass=NullPool,
                isolation_level="READ COMMITTED",
            )
            try:
                try:
                    async with engine.begin() as connection:
                        await connection.execute(
                            text(
                                """
                                UPDATE payments
                                SET status = 'voided',
                                    voided_by_admin_id = :admin_id,
                                    voided_at = now(),
                                    void_reason = 'race void'
                                WHERE id = :id
                                """
                            ),
                            {
                                "id": payment_id,
                                "admin_id": ids["admin"],
                            },
                        )
                        void_written.set()
                        await asyncio.wait_for(release_void.wait(), timeout=10)
                    return ("ok", None)
                except IntegrityError as exc:
                    return ("error", str(exc))
            finally:
                await engine.dispose()

        async def bind() -> tuple[str, str | None]:
            await asyncio.wait_for(void_written.wait(), timeout=10)
            return await _run_bind(
                url,
                _bind_statements(group_id, ids["request"], payment_id),
            )

        void_task = asyncio.create_task(void_payment())
        bind_task = asyncio.create_task(bind())
        try:
            await asyncio.wait_for(void_written.wait(), timeout=10)
            done, pending = await asyncio.wait({bind_task}, timeout=0.5)
            assert not done, "binding must wait for the voiding transaction"
            assert bind_task in pending
            release_void.set()
            void_result = await asyncio.wait_for(void_task, timeout=10)
            bind_result = await asyncio.wait_for(bind_task, timeout=10)
        finally:
            release_void.set()
            await asyncio.gather(void_task, bind_task, return_exceptions=True)

        assert void_result[0] == "ok"
        assert bind_result[0] == "error"
        assert "voided payment" in (bind_result[1] or "")

        assert await _fetchall(
            url,
            """
            SELECT status
            FROM payments
            WHERE id = :id
            """,
            {"id": payment_id},
        ) == [("voided",)]
        assert await _fetchall(
            url,
            """
            SELECT count(*)
            FROM receipts
            WHERE receipt_group_id = :group_id
              AND payment_id IS NULL
            """,
            {"group_id": group_id},
        ) == [(1,)]
        assert await _fetchall(
            url,
            """
            SELECT count(*)
            FROM receipt_group_history
            WHERE receipt_group_id = :group_id
            """,
            {"group_id": group_id},
        ) == [(0,)]

    asyncio.run(scenario())


def test_binding_first_blocks_void_and_both_commit(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    async def scenario() -> None:
        ids = await _seed_request_with_payments(url, payment_statuses=["waiting"])
        payments = ids["payments"]
        assert isinstance(payments, list)
        payment_id = payments[0]
        group_id = uuid.uuid4()
        await _seed_receipt_version(url, ids, group_id, version_no=1)

        bind_written = asyncio.Event()
        release_bind = asyncio.Event()

        async def bind() -> tuple[str, str | None]:
            engine = create_async_engine(
                url,
                poolclass=NullPool,
                isolation_level="READ COMMITTED",
            )
            try:
                try:
                    async with engine.begin() as connection:
                        for statement, params in _bind_statements(
                            group_id,
                            ids["request"],
                            payment_id,
                        ):
                            await connection.execute(text(statement), params)
                        bind_written.set()
                        await asyncio.wait_for(release_bind.wait(), timeout=10)
                    return ("ok", None)
                except IntegrityError as exc:
                    return ("error", str(exc))
            finally:
                await engine.dispose()

        async def void_payment() -> tuple[str, str | None]:
            await asyncio.wait_for(bind_written.wait(), timeout=10)
            engine = create_async_engine(
                url,
                poolclass=NullPool,
                isolation_level="READ COMMITTED",
            )
            try:
                try:
                    async with engine.begin() as connection:
                        await connection.execute(
                            text(
                                """
                                UPDATE payments
                                SET status = 'voided',
                                    voided_by_admin_id = :admin_id,
                                    voided_at = now(),
                                    void_reason = 'race void'
                                WHERE id = :id
                                """
                            ),
                            {
                                "id": payment_id,
                                "admin_id": ids["admin"],
                            },
                        )
                    return ("ok", None)
                except IntegrityError as exc:
                    return ("error", str(exc))
            finally:
                await engine.dispose()

        bind_task = asyncio.create_task(bind())
        void_task = asyncio.create_task(void_payment())
        try:
            await asyncio.wait_for(bind_written.wait(), timeout=10)
            done, pending = await asyncio.wait({void_task}, timeout=0.5)
            assert not done, "voiding must wait for the binding transaction"
            assert void_task in pending
            release_bind.set()
            bind_result = await asyncio.wait_for(bind_task, timeout=10)
            void_result = await asyncio.wait_for(void_task, timeout=10)
        finally:
            release_bind.set()
            await asyncio.gather(bind_task, void_task, return_exceptions=True)

        assert bind_result[0] == "ok"
        assert void_result[0] == "ok"
        assert await _fetchall(
            url,
            """
            SELECT status
            FROM payments
            WHERE id = :id
            """,
            {"id": payment_id},
        ) == [("voided",)]
        assert await _fetchall(
            url,
            """
            SELECT count(*)
            FROM receipts
            WHERE receipt_group_id = :group_id
              AND payment_id = :payment_id
            """,
            {"group_id": group_id, "payment_id": payment_id},
        ) == [(1,)]
        assert await _fetchall(
            url,
            """
            SELECT request_id, old_payment_id, new_payment_id
            FROM receipt_group_history
            WHERE receipt_group_id = :group_id
            """,
            {"group_id": group_id},
        ) == [(ids["request"], None, payment_id)]

    asyncio.run(scenario())


def test_concurrent_binding_and_stage1_refund_do_not_deadlock(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    async def scenario() -> None:
        ids = await _seed_request_with_payments(url, payment_statuses=["confirmed"])
        payments = ids["payments"]
        assert isinstance(payments, list)
        payment_id = payments[0]
        group_id = uuid.uuid4()
        await _seed_receipt_version(url, ids, group_id, version_no=1)

        ready = 0
        ready_event = asyncio.Event()
        go_event = asyncio.Event()
        lock = asyncio.Lock()

        async def wait_turn() -> None:
            nonlocal ready
            async with lock:
                ready += 1
                if ready == 2:
                    ready_event.set()
            await asyncio.wait_for(ready_event.wait(), timeout=10)
            go_event.set()
            await asyncio.wait_for(go_event.wait(), timeout=10)

        async def bind() -> tuple[str, str | None]:
            engine = create_async_engine(
                url,
                poolclass=NullPool,
                isolation_level="READ COMMITTED",
            )
            try:
                try:
                    async with engine.begin() as connection:
                        await wait_turn()
                        for statement, params in _bind_statements(
                            group_id,
                            ids["request"],
                            payment_id,
                        ):
                            await connection.execute(text(statement), params)
                    return ("ok", None)
                except IntegrityError as exc:
                    return ("error", str(exc))
            finally:
                await engine.dispose()

        async def create_refund() -> tuple[str, str | None]:
            engine = create_async_engine(
                url,
                poolclass=NullPool,
                isolation_level="READ COMMITTED",
            )
            try:
                try:
                    async with engine.begin() as connection:
                        await wait_turn()
                        await connection.execute(
                            text(
                                """
                                INSERT INTO payment_refunds
                                    (id, payment_id, amount, status,
                                     created_by_admin_id)
                                VALUES
                                    (:id, :payment_id, 50.00, 'pending',
                                     :admin_id)
                                """
                            ),
                            {
                                "id": uuid.uuid4(),
                                "payment_id": payment_id,
                                "admin_id": ids["admin"],
                            },
                        )
                    return ("ok", None)
                except IntegrityError as exc:
                    return ("error", str(exc))
            finally:
                await engine.dispose()

        bind_result, refund_result = await asyncio.gather(bind(), create_refund())
        assert bind_result == ("ok", None)
        assert refund_result == ("ok", None)

        assert await _fetchall(
            url,
            """
            SELECT count(*)
            FROM receipts
            WHERE receipt_group_id = :group_id
              AND payment_id = :payment_id
            """,
            {"group_id": group_id, "payment_id": payment_id},
        ) == [(1,)]
        assert await _fetchall(
            url,
            """
            SELECT count(*)
            FROM receipt_group_history
            WHERE receipt_group_id = :group_id
            """,
            {"group_id": group_id},
        ) == [(1,)]
        assert await _fetchall(
            url,
            """
            SELECT count(*)
            FROM payment_refunds
            WHERE payment_id = :payment_id
              AND status = 'pending'
            """,
            {"payment_id": payment_id},
        ) == [(1,)]

    asyncio.run(scenario())
