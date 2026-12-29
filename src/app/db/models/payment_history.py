"""Append-only payment history model for D-088 Phase 6."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import UuidPkMixin
from app.db.types import money_type, timestamptz_type, uuid_type
from app.domain.statuses import PaymentStatus

_PAYMENT_STATUS_VALUES = ", ".join(
    f"'{status.value}'" for status in PaymentStatus
)


def _matrix_condition(event: str, condition: str) -> str:
    return f"event_type <> '{event}' OR ({condition})"


class PaymentHistory(UuidPkMixin, Base):
    """An append-only record of payment changes."""

    __tablename__ = "payment_history"
    __table_args__ = (
        CheckConstraint(
            "length(btrim(event_type)) > 0",
            name="ck_payment_history_event_type_not_empty",
        ),
        CheckConstraint(
            "old_status IS NULL OR old_status IN "
            f"({_PAYMENT_STATUS_VALUES})",
            name="ck_payment_history_old_status",
        ),
        CheckConstraint(
            "new_status IS NULL OR new_status IN "
            f"({_PAYMENT_STATUS_VALUES})",
            name="ck_payment_history_new_status",
        ),
        CheckConstraint(
            "actor_type IS NULL OR actor_type IN ('client', 'admin')",
            name="ck_payment_history_actor_type",
        ),
        CheckConstraint(
            "(actor_type IS NULL "
            "AND actor_client_id IS NULL "
            "AND actor_admin_id IS NULL) "
            "OR (actor_type = 'client' "
            "AND actor_client_id IS NOT NULL "
            "AND actor_admin_id IS NULL) "
            "OR (actor_type = 'admin' "
            "AND actor_admin_id IS NOT NULL "
            "AND actor_client_id IS NULL)",
            name="ck_payment_history_actor_links",
        ),
        CheckConstraint(
            _matrix_condition(
                "payment_created",
                "old_status IS NULL "
                "AND new_status = 'awaiting_verification' "
                "AND old_amount IS NULL "
                "AND new_amount IS NOT NULL "
                "AND actor_type IS NOT NULL",
            ),
            name="ck_payment_history_created_event",
        ),
        CheckConstraint(
            _matrix_condition(
                "payment_amount_changed",
                "old_status = 'awaiting_verification' "
                "AND new_status = 'awaiting_verification' "
                "AND old_amount IS NOT NULL "
                "AND new_amount IS NOT NULL "
                "AND actor_type = 'admin'",
            ),
            name="ck_payment_history_amount_change_event",
        ),
        CheckConstraint(
            _matrix_condition(
                "payment_confirmed",
                "old_status = 'awaiting_verification' "
                "AND new_status = 'confirmed' "
                "AND old_amount IS NULL "
                "AND new_amount IS NULL "
                "AND actor_type = 'admin'",
            ),
            name="ck_payment_history_confirmed_event",
        ),
        CheckConstraint(
            _matrix_condition(
                "payment_voided",
                "old_status = 'awaiting_verification' "
                "AND new_status = 'voided' "
                "AND old_amount IS NULL "
                "AND new_amount IS NULL "
                "AND actor_type = 'admin' "
                "AND reason IS NOT NULL "
                "AND length(btrim(reason)) > 0",
            ),
            name="ck_payment_history_voided_event",
        ),
        CheckConstraint(
            _matrix_condition(
                "payment_amount_changed",
                "old_amount IS NOT NULL AND new_amount IS NOT NULL",
            ),
            name="ck_payment_history_amount_pair",
        ),
        CheckConstraint(
            _matrix_condition(
                "payment_voided",
                "reason IS NOT NULL AND length(btrim(reason)) > 0",
            ),
            name="ck_payment_history_void_reason",
        ),
        Index(
            "ix_payment_history_payment_id_created_at",
            "payment_id",
            "created_at",
        ),
        Index("ix_payment_history_actor_admin_id", "actor_admin_id"),
    )

    payment_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("payments.id", ondelete="NO ACTION"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    old_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    new_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    old_amount: Mapped[Decimal | None] = mapped_column(
        money_type(),
        nullable=True,
    )
    new_amount: Mapped[Decimal | None] = mapped_column(
        money_type(),
        nullable=True,
    )
    actor_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_client_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("clients.id", ondelete="NO ACTION"),
        nullable=True,
    )
    actor_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        timestamptz_type(),
        nullable=False,
        server_default=func.now(),
    )
