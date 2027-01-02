"""Stage 4 migration and race tests for cross-table write skew (STAGE4-WS-01)."""

from __future__ import annotations

import asyncio
from itertools import count
import uuid

import pytest
from alembic.util import CommandError
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError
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
    return f"2027-{next(_REQUEST_COUNTER):06d}"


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
                VALUES (:id, 'stage4_ws_location', 'Stage 4 WS location',
                        'Address', 'Europe/Moscow')
                """,
                {"id": ids["location"]},
            ),
            (
                "INSERT INTO sources (id, code, title) "
                "VALUES (:id, 'stage4_ws_source', 'Stage 4 WS source')",
                {"id": ids["source"]},
            ),
            (
                "INSERT INTO clients (id, first_name) "
                "VALUES (:id, 'Stage 4 WS Client')",
                {"id": ids["client"]},
            ),
            (
                """
                INSERT INTO admin_users (id, login, password_hash, role)
                VALUES (:id, 'stage4_ws_admin', 'hash', 'admin')
                """,
                {"id": ids["admin"]},
            ),
            (
                """
                INSERT INTO motorcycle_models
                    (id, model_key, title, hourly_price)
                VALUES (:id, 'stage4_ws_model', 'Stage 4 WS Model', 1000.00)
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
            "unit_code": f"STAGE4-WS-{unit_id.hex[:12]}",
        },
    )
    return unit_id


def _insert_request(url: URL, ids: dict[str, uuid.UUID]) -> uuid.UUID:
    request_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO requests
            (id, public_no, direction, source_id, client_id, location_id,
             status, created_by_admin_id)
        VALUES
            (:id, :public_no, 'service', :source_id, :client_id,
             :location_id, 'new', :admin_id)
        """,
        {
            "id": request_id,
            "public_no": _next_public_no(),
            "source_id": ids["source"],
            "client_id": ids["client"],
            "location_id": ids["location"],
            "admin_id": ids["admin"],
        },
    )
    return request_id


def _insert_booking(url: URL, request_id: uuid.UUID) -> uuid.UUID:
    booking_id = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO bookings
            (id, request_id, paid_start, paid_end, status)
        VALUES
            (:id, :request_id, '2026-07-01T10:00:00+00:00',
             '2026-07-01T12:00:00+00:00', 'tentative')
        """,
        {"id": booking_id, "request_id": request_id},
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
             '[2026-07-02T10:00:00+00:00,2026-07-02T12:00:00+00:00)',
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


async def _wait_for_ungranted_lock(
    url: URL,
    *,
    advisory_only: bool = False,
    timeout: float = 10.0,
) -> None:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    engine = create_async_engine(url, poolclass=NullPool)
    query = (
        """
        SELECT count(*)
        FROM pg_locks
        WHERE NOT granted
          AND locktype = 'advisory'
        """
        if advisory_only
        else "SELECT count(*) FROM pg_locks WHERE NOT granted"
    )
    try:
        while True:
            async with engine.connect() as connection:
                waiting = await connection.scalar(text(query))
            if waiting:
                return
            if loop.time() >= deadline:
                raise AssertionError(
                    "expected the second transaction to wait for a "
                    + ("advisory lock" if advisory_only else "lock")
                )
            await asyncio.sleep(0.02)
    finally:
        await engine.dispose()


async def _run_ordered_pair(
    url: URL,
    first_statement: tuple[str, dict[str, object]],
    second_statement: tuple[str, dict[str, object]],
    *,
    advisory_only: bool = False,
) -> tuple[tuple[str, str | None, str | None], tuple[str, str | None, str | None]]:
    """Run second statement while the first is uncommitted and holding locks.

    The second statement must actually block in PostgreSQL (verified through
    pg_locks) before the first transaction commits.  This guarantees tests do
    not accidentally run the two statements sequentially.
    """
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
        await _wait_for_ungranted_lock(url, advisory_only=advisory_only)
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


def _function_definitions(url: URL, names: tuple[str, ...]) -> dict[str, str]:
    return {
        name: str(
            _scalar(
                url,
                "SELECT pg_get_functiondef(CAST(:name AS regprocedure))",
                {"name": f"public.{name}"},
            )
        )
        for name in names
    }


def _trigger_definitions(url: URL) -> list[tuple]:
    return _fetchall(
        url,
        """
        SELECT c.relname, t.tgname, pg_get_triggerdef(t.oid)
        FROM pg_trigger t
        JOIN pg_class c ON c.oid = t.tgrelid
        WHERE NOT t.tgisinternal
          AND t.tgname IN (
              'trg_calendar_entries_cross_links',
              'trg_bookings_calendar_links',
              'trg_motorcycle_reservations_source_links'
          )
        ORDER BY c.relname, t.tgname
        """,
    )


def test_stage4_functions_and_triggers_survive_upgrade_downgrade(
    fresh_database_url: URL,
    upgrade_database,
    downgrade_database,
) -> None:
    url = fresh_database_url
    enforce_functions = (
        "enforce_calendar_entry_cross_links()",
        "enforce_booking_calendar_links()",
        "enforce_reservation_source_links()",
    )
    upgrade_database(url, "0010")
    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0010"
    original_functions = _function_definitions(url, enforce_functions)
    original_triggers = _trigger_definitions(url)
    assert len(original_triggers) == 3
    for function in (
        "lock_booking_cross_links(uuid)",
        "lock_calendar_entry_cross_links(uuid)",
    ):
        assert (
            _scalar(
                url,
                "SELECT to_regprocedure(:name)",
                {"name": f"public.{function}"},
            )
            is None
        )

    upgrade_database(url, "0011")
    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0011"
    for function in (
        "lock_booking_cross_links(uuid)",
        "lock_calendar_entry_cross_links(uuid)",
        *enforce_functions,
    ):
        assert (
            _scalar(
                url,
                "SELECT to_regprocedure(:name)",
                {"name": f"public.{function}"},
            )
            is not None
        )
    lock_definitions = _function_definitions(
        url,
        (
            "lock_booking_cross_links(uuid)",
            "lock_calendar_entry_cross_links(uuid)",
        ),
    )
    for definition in lock_definitions.values():
        assert "pg_advisory_xact_lock" in definition
    upgraded_functions = _function_definitions(url, enforce_functions)
    assert "lock_booking_cross_links" in upgraded_functions[
        "enforce_calendar_entry_cross_links()"
    ]
    assert "lock_calendar_entry_cross_links" in upgraded_functions[
        "enforce_calendar_entry_cross_links()"
    ]
    assert "lock_booking_cross_links" in upgraded_functions[
        "enforce_booking_calendar_links()"
    ]
    assert "lock_calendar_entry_cross_links" in upgraded_functions[
        "enforce_reservation_source_links()"
    ]
    assert _trigger_definitions(url) == original_triggers

    downgrade_database(url, "0010")
    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0010"
    for function in (
        "lock_booking_cross_links(uuid)",
        "lock_calendar_entry_cross_links(uuid)",
    ):
        assert (
            _scalar(
                url,
                "SELECT to_regprocedure(:name)",
                {"name": f"public.{function}"},
            )
            is None
        )
    assert _function_definitions(url, enforce_functions) == original_functions
    assert _trigger_definitions(url) == original_triggers

    upgrade_database(url, "0011")
    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0011"
    assert (
        _scalar(
            url,
            "SELECT to_regprocedure("
            "'public.lock_calendar_entry_cross_links(uuid)')",
        )
        is not None
    )
    assert _function_definitions(
        url, enforce_functions
    ) == upgraded_functions


def test_stage4_preflight_rejects_existing_mismatch_without_partial_install(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "0010")
    url = fresh_database_url
    ids = _seed_base(url)
    request_one = _insert_request(url, ids)
    request_two = _insert_request(url, ids)
    booking = _insert_booking(url, request_one)

    bad_entry = uuid.uuid4()
    _execute(url, "ALTER TABLE calendar_entries DISABLE TRIGGER USER")
    try:
        _execute(
            url,
            """
            INSERT INTO calendar_entries
                (id, entry_type, request_id, booking_id, location_id, status)
            VALUES
                (:id, 'enduro_booking', :request_id, :booking_id,
                 :location_id, 'tentative')
            """,
            {
                "id": bad_entry,
                "request_id": request_two,
                "booking_id": booking,
                "location_id": ids["location"],
            },
        )
    finally:
        _execute(url, "ALTER TABLE calendar_entries ENABLE TRIGGER USER")

    manual_note = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_note",
    )
    unit = _insert_unit(url, ids)
    bad_reservation = uuid.uuid4()
    _execute(url, "ALTER TABLE motorcycle_reservations DISABLE TRIGGER USER")
    try:
        _execute(
            url,
            """
            INSERT INTO motorcycle_reservations
                (id, unit_id, period, source_type, calendar_entry_id)
            VALUES
                (:id, :unit_id,
                 '[2026-07-03T10:00:00+00:00,2026-07-03T12:00:00+00:00)',
                 'manual_block', :calendar_entry_id)
            """,
            {
                "id": bad_reservation,
                "unit_id": unit,
                "calendar_entry_id": manual_note,
            },
        )
    finally:
        _execute(url, "ALTER TABLE motorcycle_reservations ENABLE TRIGGER USER")

    with pytest.raises((CommandError, SQLAlchemyError)) as exc_info:
        upgrade_database(url, "0011")
    message = _exception_chain_text(exc_info.value)
    assert "STAGE4-WS-01 preflight failed" in message
    assert "calendar_entries/booking request mismatches: 1" in message
    assert (
        "manual_block reservations referencing "
        "non-manual_unit_block entries: 1"
    ) in message

    assert _scalar(url, "SELECT version_num FROM alembic_version") == "0010"
    assert (
        _scalar(
            url,
            "SELECT to_regprocedure("
            "'public.lock_booking_cross_links(uuid)')",
        )
        is None
    )
    assert _scalar(
        url,
        "SELECT count(*) FROM calendar_entries WHERE id = :id",
        {"id": bad_entry},
    ) == 1
    assert _scalar(
        url,
        "SELECT count(*) FROM motorcycle_reservations WHERE id = :id",
        {"id": bad_reservation},
    ) == 1
    definition = str(
        _scalar(
            url,
            "SELECT pg_get_functiondef("
            "'public.enforce_calendar_entry_cross_links()'::regprocedure)",
        )
    )
    assert "lock_booking_cross_links" not in definition


def _assert_cross_table_invariants(url: URL) -> None:
    assert _scalar(
        url,
        """
        SELECT count(*)
        FROM calendar_entries AS ce
        JOIN bookings AS b ON b.id = ce.booking_id
        WHERE ce.entry_type = 'enduro_booking'
          AND ce.request_id IS DISTINCT FROM b.request_id
        """,
    ) == 0
    assert _scalar(
        url,
        """
        SELECT count(*)
        FROM motorcycle_reservations AS mr
        JOIN calendar_entries AS ce ON ce.id = mr.calendar_entry_id
        WHERE mr.source_type = 'manual_block'
          AND ce.entry_type IS DISTINCT FROM 'manual_unit_block'
        """,
    ) == 0


@pytest.mark.parametrize("first_actor", ["entry", "booking"])
def test_stage4_write_skew_a_insert_vs_booking_update(
    fresh_database_url: URL,
    upgrade_database,
    first_actor: str,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_base(url)
    request_one = _insert_request(url, ids)
    request_two = _insert_request(url, ids)
    booking = _insert_booking(url, request_one)
    entry_id = uuid.uuid4()

    entry_statement = (
        """
        INSERT INTO calendar_entries
            (id, entry_type, request_id, booking_id, location_id, status)
        VALUES
            (:id, 'enduro_booking', :request_id, :booking_id,
             :location_id, 'tentative')
        """,
        {
            "id": entry_id,
            "request_id": request_one,
            "booking_id": booking,
            "location_id": ids["location"],
        },
    )
    booking_statement = (
        "UPDATE bookings SET request_id = :request_id WHERE id = :id",
        {"request_id": request_two, "id": booking},
    )

    async def scenario() -> None:
        if first_actor == "entry":
            first, second = await _run_ordered_pair(
                url,
                entry_statement,
                booking_statement,
            )
        else:
            first, second = await _run_ordered_pair(
                url,
                booking_statement,
                entry_statement,
            )
        assert first[:2] == ("ok", None)
        assert second[0] == "error"
        assert second[1] == "23514"
        assert second[1] not in {"40P01", "40001"}
        if first_actor == "entry":
            assert "bookings.request_id must match linked" in (second[2] or "")
        else:
            assert "calendar_entries.enduro_booking must match" in (
                second[2] or ""
            )

    asyncio.run(scenario())
    _assert_cross_table_invariants(url)
    assert (
        _scalar(
            url,
            "SELECT request_id FROM bookings WHERE id = :id",
            {"id": booking},
        )
        == (request_one if first_actor == "entry" else request_two)
    )
    if first_actor == "entry":
        assert _scalar(url, "SELECT count(*) FROM calendar_entries") == 1
    else:
        assert _scalar(url, "SELECT count(*) FROM calendar_entries") == 0


@pytest.mark.parametrize("first_actor", ["entry_update", "booking"])
def test_stage4_write_skew_a_update_entry_vs_booking_update(
    fresh_database_url: URL,
    upgrade_database,
    first_actor: str,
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
        entry_type="manual_note",
    )

    entry_update_statement = (
        """
        UPDATE calendar_entries
        SET entry_type = 'enduro_booking',
            request_id = :request_id,
            booking_id = :booking_id
        WHERE id = :id
        """,
        {
            "request_id": request_one,
            "booking_id": booking,
            "id": entry_id,
        },
    )
    booking_statement = (
        "UPDATE bookings SET request_id = :request_id WHERE id = :id",
        {"request_id": request_two, "id": booking},
    )

    async def scenario() -> None:
        if first_actor == "entry_update":
            first, second = await _run_ordered_pair(
                url,
                entry_update_statement,
                booking_statement,
            )
        else:
            first, second = await _run_ordered_pair(
                url,
                booking_statement,
                entry_update_statement,
            )
        assert first[:2] == ("ok", None)
        assert second[0] == "error"
        assert second[1] == "23514"
        assert second[1] not in {"40P01", "40001"}
        if first_actor == "entry_update":
            assert "bookings.request_id must match linked" in (second[2] or "")
        else:
            assert "calendar_entries.enduro_booking must match" in (
                second[2] or ""
            )

    asyncio.run(scenario())
    _assert_cross_table_invariants(url)
    assert (
        _scalar(
            url,
            "SELECT request_id FROM bookings WHERE id = :id",
            {"id": booking},
        )
        == (request_one if first_actor == "entry_update" else request_two)
    )
    assert (
        _scalar(
            url,
            "SELECT entry_type FROM calendar_entries WHERE id = :id",
            {"id": entry_id},
        )
        == ("enduro_booking" if first_actor == "entry_update" else "manual_note")
    )


@pytest.mark.parametrize("first_actor", ["entry_booking_id", "booking"])
def test_stage4_write_skew_a_update_existing_link_vs_booking_update(
    fresh_database_url: URL,
    upgrade_database,
    first_actor: str,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_base(url)
    request_one = _insert_request(url, ids)
    request_two = _insert_request(url, ids)
    request_three = _insert_request(url, ids)
    booking_one = _insert_booking(url, request_one)
    booking_two = _insert_booking(url, request_two)
    entry_id = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="enduro_booking",
        request_id=request_one,
        booking_id=booking_one,
    )

    entry_statement = (
        """
        UPDATE calendar_entries
        SET booking_id = :booking_id,
            request_id = :request_id
        WHERE id = :id
        """,
        {
            "booking_id": booking_two,
            "request_id": request_two,
            "id": entry_id,
        },
    )
    booking_statement = (
        "UPDATE bookings SET request_id = :request_id WHERE id = :id",
        {"request_id": request_three, "id": booking_two},
    )

    async def scenario() -> None:
        if first_actor == "entry_booking_id":
            first, second = await _run_ordered_pair(
                url,
                entry_statement,
                booking_statement,
            )
        else:
            first, second = await _run_ordered_pair(
                url,
                booking_statement,
                entry_statement,
            )
        assert first[:2] == ("ok", None)
        assert second[0] == "error"
        assert second[1] == "23514"
        assert second[1] not in {"40P01", "40001"}
        if first_actor == "entry_booking_id":
            assert "bookings.request_id must match linked" in (second[2] or "")
        else:
            assert "calendar_entries.enduro_booking must match" in (
                second[2] or ""
            )

    asyncio.run(scenario())
    _assert_cross_table_invariants(url)
    assert _fetchall(
        url,
        """
        SELECT booking_id, request_id
        FROM calendar_entries
        WHERE id = :id
        """,
        {"id": entry_id},
    ) == [
        (
            (booking_two, request_two)
            if first_actor == "entry_booking_id"
            else (booking_one, request_one)
        )
    ]
    assert (
        _scalar(
            url,
            "SELECT request_id FROM bookings WHERE id = :id",
            {"id": booking_two},
        )
        == (request_two if first_actor == "entry_booking_id" else request_three)
    )
    assert (
        _scalar(
            url,
            "SELECT request_id FROM bookings WHERE id = :id",
            {"id": booking_one},
        )
        == request_one
    )


@pytest.mark.parametrize("first_actor", ["service_visit", "booking"])
def test_stage4_write_skew_a_promote_service_visit_vs_booking_update(
    fresh_database_url: URL,
    upgrade_database,
    first_actor: str,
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
        entry_type="service_visit",
        request_id=request_one,
    )

    entry_statement = (
        """
        UPDATE calendar_entries
        SET entry_type = 'enduro_booking',
            booking_id = :booking_id
        WHERE id = :id
        """,
        {"booking_id": booking, "id": entry_id},
    )
    booking_statement = (
        "UPDATE bookings SET request_id = :request_id WHERE id = :id",
        {"request_id": request_two, "id": booking},
    )

    async def scenario() -> None:
        if first_actor == "service_visit":
            first, second = await _run_ordered_pair(
                url,
                entry_statement,
                booking_statement,
            )
        else:
            first, second = await _run_ordered_pair(
                url,
                booking_statement,
                entry_statement,
            )
        assert first[:2] == ("ok", None)
        assert second[0] == "error"
        assert second[1] == "23514"
        assert second[1] not in {"40P01", "40001"}
        if first_actor == "service_visit":
            assert "bookings.request_id must match linked" in (second[2] or "")
        else:
            assert "calendar_entries.enduro_booking must match" in (
                second[2] or ""
            )

    asyncio.run(scenario())
    _assert_cross_table_invariants(url)
    entry_row = _fetchall(
        url,
        """
        SELECT entry_type, booking_id, request_id
        FROM calendar_entries
        WHERE id = :id
        """,
        {"id": entry_id},
    )
    if first_actor == "service_visit":
        assert entry_row == [("enduro_booking", booking, request_one)]
        assert (
            _scalar(
                url,
                "SELECT request_id FROM bookings WHERE id = :id",
                {"id": booking},
            )
            == request_one
        )
    else:
        assert entry_row == [("service_visit", None, request_one)]
        assert (
            _scalar(
                url,
                "SELECT request_id FROM bookings WHERE id = :id",
                {"id": booking},
            )
            == request_two
        )


@pytest.mark.parametrize("first_actor", ["reservation", "entry_update"])
@pytest.mark.parametrize(
    "released_at",
    [None, "2026-07-02T11:00:00+00:00"],
)
def test_stage4_write_skew_b_insert_reservation_vs_entry_type_update(
    fresh_database_url: URL,
    upgrade_database,
    first_actor: str,
    released_at: str | None,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_base(url)
    unit = _insert_unit(url, ids)
    manual_unit_entry = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_unit_block",
    )
    reservation_id = uuid.uuid4()

    reservation_statement = (
        """
        INSERT INTO motorcycle_reservations
            (id, unit_id, period, source_type, calendar_entry_id, released_at)
        VALUES
            (:id, :unit_id,
             '[2026-07-02T10:00:00+00:00,2026-07-02T12:00:00+00:00)',
             'manual_block', :calendar_entry_id,
             CAST(CAST(:released_at AS text) AS timestamptz))
        """,
        {
            "id": reservation_id,
            "unit_id": unit,
            "calendar_entry_id": manual_unit_entry,
            "released_at": released_at,
        },
    )
    entry_update_statement = (
        "UPDATE calendar_entries SET entry_type = 'manual_note' WHERE id = :id",
        {"id": manual_unit_entry},
    )

    async def scenario() -> None:
        if first_actor == "reservation":
            first, second = await _run_ordered_pair(
                url,
                reservation_statement,
                entry_update_statement,
                advisory_only=True,
            )
        else:
            first, second = await _run_ordered_pair(
                url,
                entry_update_statement,
                reservation_statement,
                advisory_only=True,
            )
        assert first[:2] == ("ok", None)
        assert second[0] == "error"
        assert second[1] == "23514"
        assert second[1] not in {"40P01", "40001"}
        if first_actor == "reservation":
            assert "manual_unit_block is referenced" in (second[2] or "")
        else:
            assert "manual_block reservation requires" in (second[2] or "")

    asyncio.run(scenario())
    _assert_cross_table_invariants(url)
    assert (
        _scalar(
            url,
            "SELECT count(*) FROM motorcycle_reservations WHERE id = :id",
            {"id": reservation_id},
        )
        == (1 if first_actor == "reservation" else 0)
    )
    assert (
        _scalar(
            url,
            "SELECT entry_type FROM calendar_entries WHERE id = :id",
            {"id": manual_unit_entry},
        )
        == (
            "manual_unit_block"
            if first_actor == "reservation"
            else "manual_note"
        )
    )


@pytest.mark.parametrize("first_actor", ["reservation_update", "entry_update"])
@pytest.mark.parametrize(
    "update_kind",
    ["calendar_entry_id", "source_type"],
)
def test_stage4_write_skew_b_update_reservation_vs_entry_type_update(
    fresh_database_url: URL,
    upgrade_database,
    first_actor: str,
    update_kind: str,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    ids = _seed_base(url)
    unit = _insert_unit(url, ids)
    request_one = _insert_request(url, ids)
    booking = _insert_booking(url, request_one)
    entry_one = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_unit_block",
    )
    entry_two = _insert_entry(
        url,
        location_id=ids["location"],
        entry_type="manual_unit_block",
    )
    if update_kind == "calendar_entry_id":
        reservation_id = _insert_reservation(
            url,
            unit_id=unit,
            source_type="manual_block",
            calendar_entry_id=entry_one,
            released_at="2026-07-02T11:00:00+00:00",
        )
        reservation_statement = (
            """
            UPDATE motorcycle_reservations
            SET calendar_entry_id = :calendar_entry_id
            WHERE id = :id
            """,
            {"calendar_entry_id": entry_two, "id": reservation_id},
        )
    else:
        reservation_id = _insert_reservation(
            url,
            unit_id=unit,
            source_type="enduro_booking",
            booking_id=booking,
            released_at="2026-07-02T11:00:00+00:00",
        )
        reservation_statement = (
            """
            UPDATE motorcycle_reservations
            SET source_type = 'manual_block',
                booking_id = NULL,
                calendar_entry_id = :calendar_entry_id
            WHERE id = :id
            """,
            {"calendar_entry_id": entry_two, "id": reservation_id},
        )
    entry_update_statement = (
        "UPDATE calendar_entries SET entry_type = 'manual_note' WHERE id = :id",
        {"id": entry_two},
    )

    async def scenario() -> None:
        if first_actor == "reservation_update":
            first, second = await _run_ordered_pair(
                url,
                reservation_statement,
                entry_update_statement,
                advisory_only=True,
            )
        else:
            first, second = await _run_ordered_pair(
                url,
                entry_update_statement,
                reservation_statement,
                advisory_only=True,
            )
        assert first[:2] == ("ok", None)
        assert second[0] == "error"
        assert second[1] == "23514"
        assert second[1] not in {"40P01", "40001"}
        if first_actor == "reservation_update":
            assert "manual_unit_block is referenced" in (second[2] or "")
        else:
            assert "manual_block reservation requires" in (second[2] or "")

    asyncio.run(scenario())
    _assert_cross_table_invariants(url)
    expected_entry = (
        entry_two
        if first_actor == "reservation_update"
        else (entry_one if update_kind == "calendar_entry_id" else None)
    )
    expected_source_type = (
        "manual_block"
        if first_actor == "reservation_update" or update_kind == "calendar_entry_id"
        else "enduro_booking"
    )
    assert (
        _scalar(
            url,
            "SELECT calendar_entry_id FROM motorcycle_reservations "
            "WHERE id = :id",
            {"id": reservation_id},
        )
        == expected_entry
    )
    assert (
        _scalar(
            url,
            "SELECT source_type FROM motorcycle_reservations WHERE id = :id",
            {"id": reservation_id},
        )
        == expected_source_type
    )
    assert (
        _scalar(
            url,
            "SELECT entry_type FROM calendar_entries WHERE id = :id",
            {"id": entry_two},
        )
        == (
            "manual_unit_block"
            if first_actor == "reservation_update"
            else "manual_note"
        )
    )
