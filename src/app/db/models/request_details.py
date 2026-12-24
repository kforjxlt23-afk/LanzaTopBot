"""Direction-specific request detail models for D-087 Phase 4."""

from __future__ import annotations

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import timestamptz_type, uuid_type


class EnduroDetails(Base):
    """Rental details for an enduro request."""

    __tablename__ = "enduro_details"
    __table_args__ = (
        CheckConstraint(
            "paid_hours BETWEEN 1 AND 7",
            name="ck_enduro_details_paid_hours_range",
        ),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        primary_key=True,
    )
    format: Mapped[str | None] = mapped_column(Text, nullable=True)
    experience: Mapped[str | None] = mapped_column(Text, nullable=True)
    track_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_at: Mapped[datetime | None] = mapped_column(
        timestamptz_type(),
        nullable=True,
    )
    paid_hours: Mapped[int] = mapped_column(Integer, nullable=False)


class ServiceDetails(Base):
    """Service description for a service request."""

    __tablename__ = "service_details"
    __table_args__ = ()

    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        primary_key=True,
    )
    description: Mapped[str] = mapped_column(Text, nullable=False)
