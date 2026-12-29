"""Append-only receipt group binding history for D-088 Phase 6."""

from __future__ import annotations

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import UuidPkMixin
from app.db.types import timestamptz_type, uuid_type


class ReceiptGroupHistory(UuidPkMixin, Base):
    """An append-only record of a receipt group binding to a payment.

    Known limitation (D-088, no ``receipt_groups`` table): because receipt
    groups exist only as a logical UUID on ``receipts``, the schema cannot
    distinguish a genuine late ``NULL -> payment_id`` binding from a manually
    crafted history row for a group whose first version was uploaded already
    bound to a payment. The schema is intentionally not extended for this.
    """

    __tablename__ = "receipt_group_history"
    __table_args__ = (
        CheckConstraint(
            "old_payment_id IS DISTINCT FROM new_payment_id",
            name="ck_receipt_group_history_payment_diff",
        ),
        Index(
            "ix_receipt_group_history_receipt_group_id_changed_at",
            "receipt_group_id",
            "changed_at",
        ),
    )

    receipt_group_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        nullable=False,
    )
    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        nullable=False,
    )
    old_payment_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("payments.id", ondelete="NO ACTION"),
        nullable=True,
    )
    new_payment_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("payments.id", ondelete="NO ACTION"),
        nullable=False,
    )
    changed_at: Mapped[datetime] = mapped_column(
        timestamptz_type(),
        nullable=False,
        server_default=func.now(),
    )
