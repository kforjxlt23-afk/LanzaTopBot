"""Payment model for D-088 Phase 6."""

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
from app.domain.statuses import ActorType, PaymentStatus

_PAYMENT_STATUS_VALUES = ", ".join(
    f"'{status.value}'" for status in PaymentStatus
)


class Payment(UuidPkMixin, TimestampMixin, Base):
    """An individual payment belonging to a request."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint(
            "amount > 0",
            name="ck_payments_amount_positive",
        ),
        check_in(
            "status",
            PaymentStatus,
            table="payments",
            rule="status",
        ),
        check_in(
            "created_by_type",
            ActorType,
            table="payments",
            rule="created_by_type",
        ),
        CheckConstraint(
            "(created_by_type = 'client' "
            "AND created_by_client_id IS NOT NULL "
            "AND created_by_admin_id IS NULL) "
            "OR (created_by_type = 'admin' "
            "AND created_by_admin_id IS NOT NULL "
            "AND created_by_client_id IS NULL)",
            name="ck_payments_created_by_links",
        ),
        CheckConstraint(
            "(status = 'awaiting_verification' "
            "AND confirmed_by_admin_id IS NULL "
            "AND confirmed_at IS NULL "
            "AND voided_by_admin_id IS NULL "
            "AND voided_at IS NULL "
            "AND void_reason IS NULL) "
            "OR (status = 'confirmed' "
            "AND confirmed_by_admin_id IS NOT NULL "
            "AND confirmed_at IS NOT NULL "
            "AND voided_by_admin_id IS NULL "
            "AND voided_at IS NULL "
            "AND void_reason IS NULL) "
            "OR (status = 'voided' "
            "AND confirmed_by_admin_id IS NULL "
            "AND confirmed_at IS NULL "
            "AND voided_by_admin_id IS NOT NULL "
            "AND voided_at IS NOT NULL "
            "AND void_reason IS NOT NULL "
            "AND length(btrim(void_reason)) > 0)",
            name="ck_payments_status_fields",
        ),
        Index("ix_payments_request_id", "request_id"),
        Index("ix_payments_status", "status"),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        nullable=False,
    )
    kind: Mapped[str | None] = mapped_column(Text, nullable=True)
    amount: Mapped[Decimal] = mapped_column(money_type(), nullable=False)
    method: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_type: Mapped[str] = mapped_column(Text, nullable=False)
    created_by_client_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("clients.id", ondelete="NO ACTION"),
        nullable=True,
    )
    created_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=True,
    )
    confirmed_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=True,
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(
        timestamptz_type(),
        nullable=True,
    )
    voided_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=True,
    )
    voided_at: Mapped[datetime | None] = mapped_column(
        timestamptz_type(),
        nullable=True,
    )
    void_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
