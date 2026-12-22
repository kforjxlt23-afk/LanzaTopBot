"""Decimal money helpers (D-074, AGENTS section 4.4).

Monetary values are ``Decimal`` only; ``float`` and ``bool`` are rejected.
Intermediate amounts keep kopeck precision and are never rounded to whole
rubles. Only the total shown to a client is rounded to a whole ruble using
``ROUND_HALF_UP`` (D-074).
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

KOPECK_QUANTUM = Decimal("0.01")
RUBLE_QUANTUM = Decimal("1")


def as_decimal(value: Decimal | int | str) -> Decimal:
    """Convert an exact numeric value to ``Decimal``.

    ``float`` and ``bool`` are forbidden because they are not exact monetary
    values.
    """
    if isinstance(value, bool) or isinstance(value, float):
        raise TypeError(
            "money values must be Decimal, int or str; float and bool are forbidden"
        )
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, str):
        return Decimal(value)
    raise TypeError(f"unsupported money value type: {type(value).__name__}")


def quantize_kopecks(value: Decimal | int | str) -> Decimal:
    """Round a monetary amount to kopeck precision (0.01) with ROUND_HALF_UP."""
    return as_decimal(value).quantize(KOPECK_QUANTUM, rounding=ROUND_HALF_UP)


def round_for_client(value: Decimal | int | str) -> Decimal:
    """Round the total shown to a client to a whole ruble (D-074)."""
    return as_decimal(value).quantize(RUBLE_QUANTUM, rounding=ROUND_HALF_UP)
