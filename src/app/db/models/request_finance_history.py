"""Append-only request finance history model for D-088 Phase 6."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import UuidPkMixin
from app.db.types import money_type, timestamptz_type, uuid_type


class RequestFinanceHistory(UuidPkMixin, Base):
    """An append-only record of request financial conditions changes."""

    __tablename__ = "request_finance_history"
    __table_args__ = (
        CheckConstraint(
            "length(btrim(event_type)) > 0",
            name="ck_request_finance_history_event_type_not_empty",
        ),
        Index(
            "ix_request_finance_history_request_id_changed_at",
            "request_id",
            "changed_at",
        ),
        Index(
            "ix_request_finance_history_changed_by_admin_id",
            "changed_by_admin_id",
        ),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    old_total_amount: Mapped[Decimal | None] = mapped_column(
        money_type(),
        nullable=True,
    )
    new_total_amount: Mapped[Decimal | None] = mapped_column(
        money_type(),
        nullable=True,
    )
    old_prepayment_required: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )
    new_prepayment_required: Mapped[bool | None] = mapped_column(
        Boolean,
        nullable=True,
    )
    old_prepayment_amount: Mapped[Decimal | None] = mapped_column(
        money_type(),
        nullable=True,
    )
    new_prepayment_amount: Mapped[Decimal | None] = mapped_column(
        money_type(),
        nullable=True,
    )
    changed_by_admin_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=False,
    )
    changed_at: Mapped[datetime] = mapped_column(
        timestamptz_type(),
        nullable=False,
        server_default=func.now(),
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
