"""Stage 4 race tests for reservation release versus overlapping insert."""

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


def _seed_unit_and_entry(url: URL) -> dict[str, uuid.UUID]:
    ids = {
        "location": uuid.uuid4(),
        "model": uuid.uuid4(),
        "unit": uuid.uuid4(),
        "calendar_entry": uuid.uuid4(),
    }
    _execute(
        url,
        "INSERT INTO locations (id, code, name, address_line, timezone) "
        "VALUES (:id, 'stage4_res_location', 'Stage 4 reservation location', "
        "'Address', 'Europe/Moscow')",
        {"id": ids["location"]},
    )
    _execute(
        url,
        "INSERT INTO motorcycle_models (id, model_key, title, hourly_price) "
        "VALUES (:id, 'stage4_res_model', 'Stage 4 reservation model', "
        "1000.00)",
        {"id": ids["model"]},
    )
    _execute(
        url,
        "INSERT INTO motorcycle_units (id, model_id, unit_code) "
        "VALUES (:id, :model_id, 'STAGE4-RES-01')",
        {"id": ids["unit"], "model_id": ids["model"]},
    )
    _execute(
        url,
        """
        INSERT INTO calendar_entries
            (id, entry_type, location_id, status)
        VALUES (:id, 'manual_unit_block', :location_id, 'tentative')
        """,
        {
            "id": ids["calendar_entry"],
            "location_id": ids["location"],
        },
    )
    return ids


def _insert_old_reservation(url: URL, ids: dict[str, uuid.UUID]) -> uuid.UUID:
    old_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, calendar_entry_id)
        VALUES
            (:id, :unit_id,
             '[2026-07-04T10:00:00+00:00,2026-07-04T12:00:00+00:00)',
             'manual_block', :calendar_entry_id)
        """,
        {
            "id": old_id,
            "unit_id": ids["unit"],
            "calendar_entry_id": ids["calendar_entry"],
        },
    )
    return old_id


def _new_reservation_statement(
    ids: dict[str, uuid.UUID],
) -> tuple[str, dict[str, object]]:
    return (
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, calendar_entry_id)
        VALUES
            (:id, :unit_id,
             '[2026-07-04T11:00:00+00:00,2026-07-04T13:00:00+00:00)',
             'manual_block', :calendar_entry_id)
        """,
        {
            "id": uuid.uuid4(),
            "unit_id": ids["unit"],
            "calendar_entry_id": ids["calendar_entry"],
        },
    )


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
                    "expected the concurrent insert to wait for a lock"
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


def test_stage4_release_unblocks_overlapping_reservation_insert(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_unit_and_entry(url)
    old_id = _insert_old_reservation(url, ids)
    new_statement = _new_reservation_statement(ids)
    release_statement = (
        """
        UPDATE motorcycle_reservations
        SET released_at = '2026-07-04T11:00:00+00:00'
        WHERE id = :id
        """,
        {"id": old_id},
    )

    async def scenario() -> None:
        first, second = await _run_ordered_pair(
            url,
            release_statement,
            new_statement,
        )
        assert first[:2] == ("ok", None)
        assert second[:2] == ("ok", None)

    asyncio.run(scenario())

    rows = _fetchall(
        url,
        """
        SELECT id, released_at IS NOT NULL
        FROM motorcycle_reservations
        ORDER BY created_at, id
        """,
    )
    assert len(rows) == 2
    assert {row[0] for row in rows} == {old_id, new_statement[1]["id"]}
    released = {row[0]: row[1] for row in rows}
    assert released[old_id] is True
    assert released[new_statement[1]["id"]] is False
    assert _scalar(
        url,
        """
        SELECT count(*)
        FROM motorcycle_reservations
        WHERE released_at IS NULL
        """,
    ) == 1
    assert _scalar(
        url,
        """
        SELECT count(*)
        FROM motorcycle_reservations AS a
        JOIN motorcycle_reservations AS b
          ON a.id < b.id
         AND a.unit_id = b.unit_id
         AND a.period && b.period
        WHERE a.released_at IS NULL
          AND b.released_at IS NULL
        """,
    ) == 0


def test_stage4_concurrent_release_and_overlap_insert_preserve_exclusion(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_unit_and_entry(url)
    old_id = _insert_old_reservation(url, ids)
    release_statement = (
        """
        UPDATE motorcycle_reservations
        SET released_at = '2026-07-04T11:00:00+00:00'
        WHERE id = :id
        """,
        {"id": old_id},
    )
    insert_statement = _new_reservation_statement(ids)

    ready = 0
    ready_event = asyncio.Event()
    go_event = asyncio.Event()
    lock = asyncio.Lock()

    async def attempt(
        statement: tuple[str, dict[str, object]],
    ) -> tuple[str, str | None, str | None]:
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
                    await connection.execute(text(statement[0]), statement[1])
                return ("ok", None, None)
            except SQLAlchemyError as exc:
                return ("error", _sqlstate(exc), str(exc))
        finally:
            await engine.dispose()

    async def scenario() -> tuple[
        tuple[str, str | None, str | None],
        tuple[str, str | None, str | None],
    ]:
        results = await asyncio.gather(
            attempt(release_statement),
            attempt(insert_statement),
        )
        return results[0], results[1]

    release_result, insert_result = asyncio.run(scenario())
    assert release_result[:2] == ("ok", None)
    if insert_result[0] == "error":
        assert insert_result[1] == "23P01"
        assert insert_result[1] not in {"40P01", "40001"}
    else:
        assert insert_result[:2] == ("ok", None)

    rows = _fetchall(
        url,
        """
        SELECT id, released_at IS NOT NULL
        FROM motorcycle_reservations
        ORDER BY created_at, id
        """,
    )
    released = {row[0]: row[1] for row in rows}
    assert released[old_id] is True
    if insert_result[0] == "ok":
        assert insert_statement[1]["id"] in released
        assert released[insert_statement[1]["id"]] is False
    else:
        assert insert_statement[1]["id"] not in released
    assert _scalar(
        url,
        """
        SELECT count(*)
        FROM motorcycle_reservations AS a
        JOIN motorcycle_reservations AS b
          ON a.id < b.id
         AND a.unit_id = b.unit_id
         AND a.period && b.period
        WHERE a.released_at IS NULL
          AND b.released_at IS NULL
        """,
    ) == 0
