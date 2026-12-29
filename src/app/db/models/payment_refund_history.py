"""Append-only payment refund history model for D-088 Phase 6."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import UuidPkMixin
from app.db.types import money_type, timestamptz_type, uuid_type
from app.domain.statuses import RefundStatus

_REFUND_STATUS_VALUES = ", ".join(
    f"'{status.value}'" for status in RefundStatus
)


def _matrix_condition(event: str, condition: str) -> str:
    return f"event_type <> '{event}' OR ({condition})"


class PaymentRefundHistory(UuidPkMixin, Base):
    """An append-only record of refund changes."""

    __tablename__ = "payment_refund_history"
    __table_args__ = (
        CheckConstraint(
            "length(btrim(event_type)) > 0",
            name="ck_payment_refund_history_event_type_not_empty",
        ),
        CheckConstraint(
            "old_status IS NULL OR old_status IN "
            f"({_REFUND_STATUS_VALUES})",
            name="ck_payment_refund_history_old_status",
        ),
        CheckConstraint(
            "new_status IS NULL OR new_status IN "
            f"({_REFUND_STATUS_VALUES})",
            name="ck_payment_refund_history_new_status",
        ),
        CheckConstraint(
            _matrix_condition(
                "refund_created",
                "old_status IS NULL "
                "AND new_status = 'pending' "
                "AND amount IS NOT NULL",
            ),
            name="ck_payment_refund_history_created_event",
        ),
        CheckConstraint(
            _matrix_condition(
                "refund_completed",
                "old_status = 'pending' AND new_status = 'completed'",
            ),
            name="ck_payment_refund_history_completed_event",
        ),
        CheckConstraint(
            _matrix_condition(
                "refund_cancelled",
                "old_status = 'pending' "
                "AND new_status = 'cancelled' "
                "AND reason IS NOT NULL "
                "AND length(btrim(reason)) > 0",
            ),
            name="ck_payment_refund_history_cancelled_event",
        ),
        Index(
            "ix_payment_refund_history_refund_id_created_at",
            "refund_id",
            "created_at",
        ),
    )

    refund_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("payment_refunds.id", ondelete="NO ACTION"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    old_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    amount: Mapped[Decimal | None] = mapped_column(
        money_type(),
        nullable=True,
    )
    changed_by_admin_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=False,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        timestamptz_type(),
        nullable=False,
        server_default=func.now(),
    )
