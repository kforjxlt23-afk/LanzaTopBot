"""Calendar entry model for D-087 Phase 5."""

from __future__ import annotations

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.constraints import check_in
from app.db.mixins import TimestampMixin, UuidPkMixin
from app.db.types import timestamptz_type, uuid_type
from app.domain.statuses import BookingStatus, CalendarEntryType


class CalendarEntry(UuidPkMixin, TimestampMixin, Base):
    """An entry of the shared calendar."""

    __tablename__ = "calendar_entries"
    __table_args__ = (
        UniqueConstraint("booking_id", name="uq_calendar_entries_booking_id"),
        check_in(
            "entry_type",
            CalendarEntryType,
            table="calendar_entries",
            rule="entry_type",
        ),
        check_in("status", BookingStatus, table="calendar_entries", rule="status"),
        CheckConstraint(
            "(entry_type = 'enduro_booking' "
            "AND request_id IS NOT NULL AND booking_id IS NOT NULL) "
            "OR (entry_type = 'service_visit' "
            "AND request_id IS NOT NULL AND booking_id IS NULL) "
            "OR (entry_type IN ('manual_note', 'manual_unit_block') "
            "AND request_id IS NULL AND booking_id IS NULL)",
            name="ck_calendar_entries_type_links",
        ),
        CheckConstraint(
            "(start_at IS NULL AND end_at IS NULL) "
            "OR (start_at IS NOT NULL AND end_at IS NOT NULL)",
            name="ck_calendar_entries_time_bounds_paired",
        ),
        CheckConstraint(
            "start_at IS NULL OR end_at > start_at",
            name="ck_calendar_entries_end_after_start",
        ),
        Index("ix_calendar_entries_request_id", "request_id"),
        Index(
            "ix_calendar_entries_location_id_start_at",
            "location_id",
            "start_at",
        ),
    )

    entry_type: Mapped[str] = mapped_column(Text, nullable=False)
    request_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        nullable=True,
    )
    booking_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("bookings.id", ondelete="NO ACTION"),
        nullable=True,
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("locations.id", ondelete="NO ACTION"),
        nullable=False,
    )
    start_at: Mapped[datetime | None] = mapped_column(
        timestamptz_type(),
        nullable=True,
    )
    end_at: Mapped[datetime | None] = mapped_column(
        timestamptz_type(),
        nullable=True,
    )
    status: Mapped[str] = mapped_column(Text, nullable=False)
