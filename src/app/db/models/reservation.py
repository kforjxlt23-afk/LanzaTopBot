"""Motorcycle reservation model for D-087 Phase 5."""

from __future__ import annotations

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.constraints import exclude_name
from app.db.mixins import CreatedAtMixin, UuidPkMixin
from app.db.types import timestamptz_type, tstzrange_type, uuid_type


class MotorcycleReservation(UuidPkMixin, CreatedAtMixin, Base):
    """A reservation of a physical motorcycle unit for a period."""

    __tablename__ = "motorcycle_reservations"
    __table_args__ = (
        CheckConstraint(
            "source_type IN ('enduro_booking', 'manual_block')",
            name="ck_motorcycle_reservations_source_type",
        ),
        CheckConstraint(
            "(source_type = 'enduro_booking' "
            "AND booking_id IS NOT NULL AND calendar_entry_id IS NULL) "
            "OR (source_type = 'manual_block' "
            "AND calendar_entry_id IS NOT NULL AND booking_id IS NULL)",
            name="ck_motorcycle_reservations_source_links",
        ),
        CheckConstraint(
            "NOT isempty(period) "
            "AND lower_inc(period) "
            "AND NOT upper_inc(period)",
            name="ck_motorcycle_reservations_period_nonempty_half_open",
        ),
        ExcludeConstraint(
            ("unit_id", "="),
            ("period", "&&"),
            name=exclude_name("motorcycle_reservations", "unit_period"),
            using="gist",
            where=text("released_at IS NULL"),
        ),
        Index("ix_motorcycle_reservations_unit_id", "unit_id"),
        Index(
            "ix_motorcycle_reservations_booking_id",
            "booking_id",
            postgresql_where=text("booking_id IS NOT NULL"),
        ),
        Index(
            "ix_motorcycle_reservations_calendar_entry_id",
            "calendar_entry_id",
            postgresql_where=text("calendar_entry_id IS NOT NULL"),
        ),
    )

    unit_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("motorcycle_units.id", ondelete="NO ACTION"),
        nullable=False,
    )
    period = mapped_column(tstzrange_type(), nullable=False)
    source_type: Mapped[str] = mapped_column(Text, nullable=False)
    booking_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("bookings.id", ondelete="NO ACTION"),
        nullable=True,
    )
    calendar_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("calendar_entries.id", ondelete="NO ACTION"),
        nullable=True,
    )
    released_at: Mapped[datetime | None] = mapped_column(
        timestamptz_type(),
        nullable=True,
    )
