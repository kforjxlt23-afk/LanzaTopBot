"""Reusable declarative mixins for D-087 ORM models.

Decisions:

* Q7: UUID primary keys are generated in Python by ``uuid.uuid4``; no database
  default (``gen_random_uuid()``) is added.
* Q6: ``updated_at`` uses ``server_default=func.now()`` and ``onupdate=func.now()``;
  no database trigger is created.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column


class UuidPkMixin:
    """UUID primary key generated in Python (Q7)."""

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )


class CreatedAtMixin:
    """``created_at TIMESTAMPTZ NOT NULL`` with server default ``now()``."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )


class UpdatedAtMixin:
    """``updated_at TIMESTAMPTZ NOT NULL`` with server default and ORM onupdate."""

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class TimestampMixin(CreatedAtMixin, UpdatedAtMixin):
    """``created_at`` + ``updated_at``.

    ``created_at`` is declared exactly once in :class:`CreatedAtMixin`; it is
    inherited here and not redeclared.
    """
