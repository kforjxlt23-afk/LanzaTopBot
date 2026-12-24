"""Atomic annual request-number allocation for D-087.

Numbers use the ``YYYY-NNNNNN`` format and are shared by enduro and service
requests. The year is the calendar year of request creation in
``Europe/Moscow``. The annual counter never rolls over within a year.
"""

from __future__ import annotations

from datetime import datetime, timezone
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession

from app.config import ConfigurationError

REQUEST_NUMBER_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{6}$")
MAX_REQUEST_NUMBER = 999999
REQUEST_NUMBER_YEAR_MIN = 1000
REQUEST_NUMBER_YEAR_MAX = 9999

try:
    MOSCOW_TZ = ZoneInfo("Europe/Moscow")
except ZoneInfoNotFoundError as exc:
    raise ConfigurationError(
        "Europe/Moscow timezone data is unavailable; "
        "install the 'tzdata' package"
    ) from exc

_ALLOCATE_STATEMENT = text(
    """
    INSERT INTO request_number_sequences (year, last_value)
    VALUES (:year, 1)
    ON CONFLICT (year) DO UPDATE
    SET last_value = request_number_sequences.last_value + 1
    WHERE request_number_sequences.last_value < 999999
    RETURNING last_value
    """
)


class RequestNumberExhausted(RuntimeError):
    """Raised when the annual request-number limit (999999) is reached."""

    def __init__(self, year: int) -> None:
        self.year = year
        super().__init__(
            f"Request number limit for year {year} is exhausted "
            f"(maximum {MAX_REQUEST_NUMBER})"
        )


def moscow_year(moment: datetime | None = None) -> int:
    """Return the calendar year of ``moment`` in Europe/Moscow."""
    if moment is None:
        moment = datetime.now(timezone.utc)
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("moment must be timezone-aware")
    return moment.astimezone(MOSCOW_TZ).year


def format_request_number(year: int, sequence: int) -> str:
    """Format a year and a 1..999999 sequence as ``YYYY-NNNNNN``."""
    if isinstance(year, bool) or not isinstance(year, int):
        raise TypeError("year must be an integer")
    if isinstance(sequence, bool) or not isinstance(sequence, int):
        raise TypeError("sequence must be an integer")
    if not REQUEST_NUMBER_YEAR_MIN <= year <= REQUEST_NUMBER_YEAR_MAX:
        raise ValueError("year must contain four digits")
    if not 1 <= sequence <= MAX_REQUEST_NUMBER:
        raise ValueError(
            f"sequence must be between 1 and {MAX_REQUEST_NUMBER}"
        )
    return f"{year:04d}-{sequence:06d}"


async def allocate_request_number(
    connection: AsyncConnection | AsyncSession,
    *,
    moment: datetime | None = None,
) -> str:
    """Atomically allocate and format the next request number.

    The caller owns the transaction. Under concurrent calls the PostgreSQL
    upsert serializes increments on the ``(year)`` row, so every returned
    number is unique. If the annual limit is exhausted, no row is returned and
    :class:`RequestNumberExhausted` is raised without rolling over.
    """
    year = moscow_year(moment)
    result = await connection.execute(_ALLOCATE_STATEMENT, {"year": year})
    sequence = result.scalar_one_or_none()
    if sequence is None:
        raise RequestNumberExhausted(year)
    return format_request_number(year, int(sequence))
