"""Read-only ORM mapping for the D-088 ``request_payment_summary`` VIEW.

The view is intentionally kept outside ``Base.metadata`` so Alembic sees
exactly the 28 physical tables and does not attempt to manage the view as a
table. The separate declarative base only exists to map SELECT results.
"""

from __future__ import annotations

from decimal import Decimal
import uuid

from sqlalchemy import MetaData, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.db.types import money_type, uuid_type


class _RequestPaymentSummaryBase(DeclarativeBase):
    metadata = MetaData()


class RequestPaymentSummary(_RequestPaymentSummaryBase):
    """Read-only representation of a row from ``request_payment_summary``."""

    __tablename__ = "request_payment_summary"

    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        primary_key=True,
        nullable=False,
    )
    total_amount: Mapped[Decimal | None] = mapped_column(
        money_type(),
        nullable=True,
    )
    confirmed_amount: Mapped[Decimal] = mapped_column(
        money_type(),
        nullable=False,
    )
    awaiting_amount: Mapped[Decimal] = mapped_column(
        money_type(),
        nullable=False,
    )
    voided_amount: Mapped[Decimal] = mapped_column(
        money_type(),
        nullable=False,
    )
    completed_refund_amount: Mapped[Decimal] = mapped_column(
        money_type(),
        nullable=False,
    )
    pending_refund_amount: Mapped[Decimal] = mapped_column(
        money_type(),
        nullable=False,
    )
    cancelled_refund_amount: Mapped[Decimal] = mapped_column(
        money_type(),
        nullable=False,
    )
    net_paid_amount: Mapped[Decimal] = mapped_column(
        money_type(),
        nullable=False,
    )
    remaining_amount: Mapped[Decimal | None] = mapped_column(
        money_type(),
        nullable=True,
    )
    overpaid_amount: Mapped[Decimal | None] = mapped_column(
        money_type(),
        nullable=True,
    )
    available_refund_amount: Mapped[Decimal] = mapped_column(
        money_type(),
        nullable=False,
    )
    aggregate_status: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )


REQUEST_PAYMENT_SUMMARY_TABLE = RequestPaymentSummary.__table__
