"""Request, draft and numbering models for D-087 Phase 4."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.constraints import check_in
from app.db.mixins import TimestampMixin, UuidPkMixin
from app.db.types import jsonb_type, money_type, timestamptz_type, uuid_type
from app.domain.statuses import RequestDirection, RequestStatus


class RequestNumberSequence(Base):
    """Annual request-number counter."""

    __tablename__ = "request_number_sequences"
    __table_args__ = (
        CheckConstraint(
            "last_value BETWEEN 1 AND 999999",
            name="ck_request_number_sequences_last_value_range",
        ),
    )

    year: Mapped[int] = mapped_column(
        SmallInteger,
        primary_key=True,
        autoincrement=False,
    )
    last_value: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("1"),
    )


class Request(UuidPkMixin, TimestampMixin, Base):
    """A rental or service request."""

    __tablename__ = "requests"
    __table_args__ = (
        UniqueConstraint("public_no", name="uq_requests_public_no"),
        CheckConstraint(
            "public_no ~ '^[0-9]{4}-[0-9]{6}$'",
            name="ck_requests_public_no_format",
        ),
        check_in("direction", RequestDirection, table="requests", rule="direction"),
        check_in("status", RequestStatus, table="requests", rule="status"),
        CheckConstraint(
            "total_amount IS NULL OR total_amount >= 0",
            name="ck_requests_total_amount_non_negative",
        ),
        Index("ix_requests_source_id", "source_id"),
        Index("ix_requests_client_id", "client_id"),
        Index("ix_requests_location_id", "location_id"),
        Index("ix_requests_created_by_admin_id", "created_by_admin_id"),
        Index("ix_requests_status", "status"),
        Index("ix_requests_created_at", "created_at"),
    )

    public_no: Mapped[str] = mapped_column(Text, nullable=False)
    direction: Mapped[str] = mapped_column(Text, nullable=False)
    source_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("sources.id", ondelete="NO ACTION"),
        nullable=False,
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("clients.id", ondelete="NO ACTION"),
        nullable=False,
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("locations.id", ondelete="NO ACTION"),
        nullable=False,
    )
    contact_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    contact_phone: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    total_amount: Mapped[Decimal | None] = mapped_column(
        money_type(),
        nullable=True,
    )
    admin_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=True,
    )


class RequestDraft(UuidPkMixin, TimestampMixin, Base):
    """A durable request draft with a seven-day activity TTL."""

    __tablename__ = "request_drafts"
    __table_args__ = (
        UniqueConstraint(
            "submitted_request_id",
            name="uq_request_drafts_submitted_request_id",
        ),
        check_in("direction", RequestDirection, table="request_drafts", rule="direction"),
        CheckConstraint(
            "expires_at > created_at",
            name="ck_request_drafts_expires_after_created",
        ),
        Index("ix_request_drafts_client_id", "client_id"),
        Index("ix_request_drafts_expires_at", "expires_at"),
    )

    client_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("clients.id", ondelete="NO ACTION"),
        nullable=True,
    )
    direction: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict[str, object] | None] = mapped_column(
        jsonb_type(),
        nullable=True,
    )
    expires_at: Mapped[datetime] = mapped_column(
        timestamptz_type(),
        nullable=False,
    )
    submitted_request_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        nullable=True,
    )
    deactivated_at: Mapped[datetime | None] = mapped_column(
        timestamptz_type(),
        nullable=True,
    )
