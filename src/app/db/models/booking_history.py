"""Append-only booking status history model for D-087 Phase 5."""

from __future__ import annotations

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.constraints import check_in
from app.db.mixins import UuidPkMixin
from app.db.types import timestamptz_type, uuid_type
from app.domain.statuses import BookingStatus

_BOOKING_STATUS_VALUES = ", ".join(f"'{status.value}'" for status in BookingStatus)


class BookingStatusHistory(UuidPkMixin, Base):
    """An append-only record of a booking status change."""

    __tablename__ = "booking_status_history"
    __table_args__ = (
        check_in(
            "to_status",
            BookingStatus,
            table="booking_status_history",
            rule="to_status",
        ),
        CheckConstraint(
            f"from_status IS NULL OR from_status IN ({_BOOKING_STATUS_VALUES})",
            name="ck_booking_status_history_from_status",
        ),
        Index(
            "ix_booking_status_history_booking_id_changed_at",
            "booking_id",
            "changed_at",
        ),
        Index(
            "ix_booking_status_history_changed_by_admin_id",
            "changed_by_admin_id",
        ),
    )

    booking_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("bookings.id", ondelete="NO ACTION"),
        nullable=False,
    )
    from_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    to_status: Mapped[str] = mapped_column(Text, nullable=False)
    changed_at: Mapped[datetime] = mapped_column(
        timestamptz_type(),
        nullable=False,
        server_default=func.now(),
    )
    changed_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=True,
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
