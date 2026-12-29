"""Receipt model for D-088 Phase 6."""

from __future__ import annotations

from datetime import datetime
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.constraints import check_in
from app.db.mixins import UuidPkMixin
from app.db.types import timestamptz_type, uuid_type
from app.domain.statuses import ActorType


class Receipt(UuidPkMixin, Base):
    """A versioned receipt belonging to a request and optionally a payment."""

    __tablename__ = "receipts"
    __table_args__ = (
        CheckConstraint(
            "version_no > 0",
            name="ck_receipts_version_no_positive",
        ),
        check_in(
            "uploaded_by_type",
            ActorType,
            table="receipts",
            rule="uploaded_by_type",
        ),
        CheckConstraint(
            "(uploaded_by_type = 'client' "
            "AND uploaded_by_client_id IS NOT NULL "
            "AND uploaded_by_admin_id IS NULL) "
            "OR (uploaded_by_type = 'admin' "
            "AND uploaded_by_admin_id IS NOT NULL "
            "AND uploaded_by_client_id IS NULL)",
            name="ck_receipts_uploaded_by_links",
        ),
        UniqueConstraint(
            "storage_key",
            name="uq_receipts_storage_key",
        ),
        UniqueConstraint(
            "receipt_group_id",
            "version_no",
            name="uq_receipts_receipt_group_id_version_no",
        ),
        Index("ix_receipts_request_id", "request_id"),
        Index("ix_receipts_payment_id", "payment_id"),
        Index("ix_receipts_receipt_group_id", "receipt_group_id"),
        Index(
            "uq_receipts_current_per_group",
            "receipt_group_id",
            unique=True,
            postgresql_where=text("is_current"),
        ),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        nullable=False,
    )
    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("payments.id", ondelete="NO ACTION"),
        nullable=True,
    )
    receipt_group_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        nullable=False,
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    is_current: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )
    replaced_at: Mapped[datetime | None] = mapped_column(
        timestamptz_type(),
        nullable=True,
    )
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    original_filename: Mapped[str | None] = mapped_column(Text, nullable=True)
    mime_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    upload_source: Mapped[str] = mapped_column(Text, nullable=False)
    uploaded_by_type: Mapped[str] = mapped_column(Text, nullable=False)
    uploaded_by_client_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("clients.id", ondelete="NO ACTION"),
        nullable=True,
    )
    uploaded_by_admin_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("admin_users.id", ondelete="NO ACTION"),
        nullable=True,
    )
    uploaded_at: Mapped[datetime] = mapped_column(
        timestamptz_type(),
        nullable=False,
        server_default=func.now(),
    )
