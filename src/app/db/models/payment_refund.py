"""Payment refund model for D-088 Phase 6."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.constraints import check_in
from app.db.mixins import TimestampMixin, UuidPkMixin
from app.db.types import money_type, timestamptz_type, uuid_type
from app.domain.statuses import RefundStatus


class PaymentRefund(UuidPkMixin, TimestampMixin, Base):
    """A manual refund against a confirmed payment."""

    __tablename__ = "payment_refunds"
    __table_args__ = (
        CheckConstraint(
            "amount > 0",
            name="ck_payment_refunds_amount_positive",
        ),
        check_in(
            "status",
            RefundStatus,
            table="payment_refunds",
            rule="status",
        ),
        CheckConstraint(
            "(status = 'pending' "
            "AND completed_by_admin_id IS NULL "
            "AND completed_at IS NULL "
            "AND cancelled_by_admin_id IS NULL "
            "AND cancelled_at IS NULL "
            "AND cancel_reason IS NULL) "
            "OR (status = 'completed' "
            "AND completed_by_admin_id IS NOT NULL "
            "AND completed_at IS NOT NULL "
            "AND cancelled_by_admin_id IS NULL "
            "AND cancelled_at IS NULL "
            "AND cancel_reason IS NULL) "
            "OR (status = 'cancelled' "
            "AND completed_by_admin_id IS NULL "
            "AND completed_at IS NULL "
            "AND cancelled_by_admin_id IS NOT NULL "
            "AND cancelled_at IS NOT NULL "
            "AND cancel_reason IS NOT NULL "
            "AND length(btrim(cancel_reason)) > 0)",
            name="ck_payment_refunds_status_fields",
        ),
        Index("ix_payment_refunds_payment_id", "payment_id"),
        Index("ix_payment_refunds_status", "status"),
    )

    payment_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("payments.id", ondelete="NO ACTION"),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(money_type(), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_admin_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=False,
    )
    completed_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=True,
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        timestamptz_type(),
        nullable=True,
    )
    cancelled_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=True,
    )
    cancelled_at: Mapped[datetime | None] = mapped_column(
        timestamptz_type(),
        nullable=True,
    )
    cancel_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
