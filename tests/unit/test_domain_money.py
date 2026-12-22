"""Unit tests for Decimal-only money helpers."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.domain.money import (
    KOPECK_QUANTUM,
    RUBLE_QUANTUM,
    as_decimal,
    quantize_kopecks,
    round_for_client,
)


def test_quantum_constants() -> None:
    assert KOPECK_QUANTUM == Decimal("0.01")
    assert RUBLE_QUANTUM == Decimal("1")


@pytest.mark.parametrize("value", [1.5, 0.0, -10.25])
def test_as_decimal_rejects_float(value: float) -> None:
    with pytest.raises(TypeError):
        as_decimal(value)


@pytest.mark.parametrize("value", [True, False])
def test_as_decimal_rejects_bool(value: bool) -> None:
    with pytest.raises(TypeError):
        as_decimal(value)


@pytest.mark.parametrize("value", [None, [1], {"amount": 1}])
def test_as_decimal_rejects_unsupported_types(value: object) -> None:
    with pytest.raises(TypeError):
        as_decimal(value)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Decimal("10.50"), Decimal("10.50")),
        (10, Decimal("10")),
        ("10.50", Decimal("10.50")),
    ],
)
def test_as_decimal_returns_decimal(
    value: Decimal | int | str,
    expected: Decimal,
) -> None:
    result = as_decimal(value)

    assert isinstance(result, Decimal)
    assert result == expected


def test_quantize_kopecks_keeps_kopeck_precision() -> None:
    assert quantize_kopecks(Decimal("1234.50")) == Decimal("1234.50")
    assert quantize_kopecks(Decimal("10.004")) == Decimal("10.00")
    assert quantize_kopecks(Decimal("10.005")) == Decimal("10.01")
    assert quantize_kopecks(3) == Decimal("3.00")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Decimal("0.49"), Decimal("0")),
        (Decimal("0.50"), Decimal("1")),
        (Decimal("1.50"), Decimal("2")),
        (Decimal("2.50"), Decimal("3")),
        (Decimal("1234.49"), Decimal("1234")),
        (Decimal("1234.50"), Decimal("1235")),
        (Decimal("1235.50"), Decimal("1236")),
    ],
)
def test_round_for_client_uses_half_up_to_whole_ruble(
    value: Decimal,
    expected: Decimal,
) -> None:
    result = round_for_client(value)

    assert isinstance(result, Decimal)
    assert result == expected


@pytest.mark.parametrize(
    "func",
    [quantize_kopecks, round_for_client],
)
def test_rounding_helpers_reject_float(func) -> None:
    with pytest.raises(TypeError):
        func(10.5)
