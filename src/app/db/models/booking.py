"""Booking model for D-087 Phase 5."""

from __future__ import annotations

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.constraints import check_in
from app.db.mixins import TimestampMixin, UuidPkMixin
from app.db.types import timestamptz_type, uuid_type
from app.domain.statuses import BookingStatus


class Booking(UuidPkMixin, TimestampMixin, Base):
    """A rental booking attached to a request."""

    __tablename__ = "bookings"
    __table_args__ = (
        UniqueConstraint("request_id", name="uq_bookings_request_id"),
        CheckConstraint(
            "paid_end > paid_start",
            name="ck_bookings_paid_end_after_start",
        ),
        check_in("status", BookingStatus, table="bookings", rule="status"),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        nullable=False,
    )
    paid_start: Mapped[datetime] = mapped_column(
        timestamptz_type(),
        nullable=False,
    )
    paid_end: Mapped[datetime] = mapped_column(
        timestamptz_type(),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(Text, nullable=False)
    confirmed_by: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=True,
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(
        timestamptz_type(),
        nullable=True,
    )
