"""Unit tests for atomic request numbering helpers (D-087 Phase 4)."""

from __future__ import annotations

from datetime import datetime, timezone
import importlib.util
import inspect
import zoneinfo
from zoneinfo import ZoneInfo

import pytest

import app.db.request_numbering as request_numbering
from app.config import ConfigurationError
from app.db.request_numbering import (
    MAX_REQUEST_NUMBER,
    MOSCOW_TZ,
    REQUEST_NUMBER_PATTERN,
    RequestNumberExhausted,
    _ALLOCATE_STATEMENT,
    allocate_request_number,
    format_request_number,
    moscow_year,
)


def test_format_request_number_zero_pads_year_and_sequence() -> None:
    assert format_request_number(2026, 1) == "2026-000001"
    assert format_request_number(2026, 999999) == "2026-999999"
    assert REQUEST_NUMBER_PATTERN.fullmatch(format_request_number(2026, 42))


def test_format_rejects_invalid_year_and_sequence() -> None:
    for year, sequence in (
        (999, 1),
        (10000, 1),
        (2026, 0),
        (2026, MAX_REQUEST_NUMBER + 1),
    ):
        with pytest.raises(ValueError):
            format_request_number(year, sequence)

    with pytest.raises(TypeError):
        format_request_number(True, 1)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        format_request_number(2026, True)  # type: ignore[arg-type]


def test_moscow_tz_is_iana_zoneinfo() -> None:
    assert isinstance(MOSCOW_TZ, ZoneInfo)
    assert MOSCOW_TZ.key == "Europe/Moscow"


def test_missing_moscow_timezone_data_raises_configuration_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module_path = request_numbering.__file__
    assert module_path is not None

    def missing_zone(key: str) -> ZoneInfo:
        raise zoneinfo.ZoneInfoNotFoundError(key)

    monkeypatch.setattr(zoneinfo, "ZoneInfo", missing_zone)
    spec = importlib.util.spec_from_file_location(
        "_test_request_numbering_missing_tz",
        module_path,
    )
    assert spec is not None
    assert spec.loader is not None

    with pytest.raises(ConfigurationError) as exc_info:
        spec.loader.exec_module(importlib.util.module_from_spec(spec))

    message = str(exc_info.value)
    assert "Europe/Moscow" in message
    assert "tzdata" in message

    class _UnexpectedZoneError(RuntimeError):
        pass

    def failing_zone(key: str) -> ZoneInfo:
        raise _UnexpectedZoneError(key)

    monkeypatch.setattr(zoneinfo, "ZoneInfo", failing_zone)
    spec = importlib.util.spec_from_file_location(
        "_test_request_numbering_unexpected_tz_error",
        module_path,
    )
    assert spec is not None
    assert spec.loader is not None

    with pytest.raises(_UnexpectedZoneError):
        spec.loader.exec_module(importlib.util.module_from_spec(spec))


def test_moscow_year_uses_msk_boundary() -> None:
    last_utc_moment = datetime(2026, 12, 31, 20, 59, tzinfo=timezone.utc)
    first_msk_moment = datetime(2026, 12, 31, 21, 0, tzinfo=timezone.utc)

    assert moscow_year(last_utc_moment) == 2026
    assert moscow_year(first_msk_moment) == 2027


def test_moscow_year_uses_iana_zone_for_aware_moments() -> None:
    assert moscow_year(datetime(2026, 12, 31, 23, 30, tzinfo=MOSCOW_TZ)) == 2026
    assert moscow_year(datetime(2027, 1, 1, 0, 0, tzinfo=MOSCOW_TZ)) == 2027


def test_moscow_year_boundary_uses_exact_utc_moments() -> None:
    assert (
        moscow_year(datetime(2026, 12, 31, 20, 59, 59, tzinfo=timezone.utc))
        == 2026
    )
    assert (
        moscow_year(datetime(2026, 12, 31, 21, 0, 0, tzinfo=timezone.utc))
        == 2027
    )


def test_request_numbering_does_not_use_fixed_utc_plus_three() -> None:
    source = inspect.getsource(request_numbering)

    assert "timezone(timedelta" not in source
    assert "timedelta(hours=3)" not in source
    assert 'ZoneInfo("Europe/Moscow")' in source


def test_moscow_year_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError, match="timezone-aware"):
        moscow_year(datetime(2026, 12, 31, 23, 59))


def test_allocate_statement_is_atomic_and_guards_limit() -> None:
    sql = str(_ALLOCATE_STATEMENT)
    normalized = " ".join(sql.split())

    assert "INSERT INTO request_number_sequences" in normalized
    assert "ON CONFLICT (year) DO UPDATE" in normalized
    assert "last_value < 999999" in normalized
    assert "RETURNING last_value" in normalized


class _FakeResult:
    def __init__(self, value: int | None) -> None:
        self._value = value

    def scalar_one_or_none(self) -> int | None:
        return self._value


class _FakeConnection:
    def __init__(self, value: int | None) -> None:
        self.value = value
        self.calls: list[tuple[object, dict[str, object]]] = []

    async def execute(
        self,
        statement: object,
        params: dict[str, object],
    ) -> _FakeResult:
        self.calls.append((statement, params))
        return _FakeResult(self.value)


async def test_allocate_request_number_formats_result() -> None:
    connection = _FakeConnection(1)

    public_no = await allocate_request_number(
        connection,  # type: ignore[arg-type]
        moment=datetime(2026, 12, 31, 21, 0, tzinfo=timezone.utc),
    )

    assert public_no == "2027-000001"
    assert connection.calls[0][1] == {"year": 2027}


async def test_allocate_request_number_raises_on_exhaustion_without_rollover() -> None:
    connection = _FakeConnection(None)

    with pytest.raises(RequestNumberExhausted, match="2026"):
        await allocate_request_number(
            connection,  # type: ignore[arg-type]
            moment=datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc),
        )

    assert connection.calls[0][1] == {"year": 2026}
