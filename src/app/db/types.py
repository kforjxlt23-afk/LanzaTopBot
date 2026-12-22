"""Shared SQLAlchemy column types for D-087 models.

Factory functions return fresh type instances so columns never share mutable
type state. Values are stored as follows:

* UUID -> PostgreSQL ``UUID`` (Python ``uuid.UUID``);
* time -> ``TIMESTAMPTZ`` (UTC storage, displayed in ``Europe/Moscow``);
* money -> ``NUMERIC(12, 2)`` with ``Decimal``;
* JSON -> ``JSONB``;
* reservation period -> ``TSTZRANGE``.
"""

from __future__ import annotations

from sqlalchemy import DateTime, Numeric, Uuid
from sqlalchemy.dialects.postgresql import JSONB, TSTZRANGE

MONEY_PRECISION = 12
MONEY_SCALE = 2


def uuid_type() -> Uuid:
    """Return the UUID column type used by all primary keys."""
    return Uuid(as_uuid=True)


def timestamptz_type() -> DateTime:
    """Return a timezone-aware timestamp type (``TIMESTAMPTZ``)."""
    return DateTime(timezone=True)


def money_type() -> Numeric:
    """Return the monetary type ``NUMERIC(12, 2)`` with ``Decimal`` results."""
    return Numeric(MONEY_PRECISION, MONEY_SCALE, asdecimal=True)


def jsonb_type() -> JSONB:
    """Return the PostgreSQL ``JSONB`` type."""
    return JSONB()


def tstzrange_type() -> TSTZRANGE:
    """Return the PostgreSQL ``TSTZRANGE`` type used for reservations."""
    return TSTZRANGE()
