"""Append-only request status history model for D-087 Phase 4."""

from __future__ import annotations

from datetime import datetime
import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.constraints import check_in
from app.db.mixins import UuidPkMixin
from app.db.types import timestamptz_type, uuid_type
from app.domain.statuses import RequestStatus

_STATUS_VALUES = ", ".join(f"'{status.value}'" for status in RequestStatus)


class RequestStatusHistory(UuidPkMixin, Base):
    """An append-only record of a request status change."""

    __tablename__ = "request_status_history"
    __table_args__ = (
        check_in(
            "to_status",
            RequestStatus,
            table="request_status_history",
            rule="to_status",
        ),
        CheckConstraint(
            f"from_status IS NULL OR from_status IN ({_STATUS_VALUES})",
            name="ck_request_status_history_from_status",
        ),
        Index(
            "ix_request_status_history_request_id_changed_at",
            "request_id",
            "changed_at",
        ),
        Index(
            "ix_request_status_history_changed_by_admin_id",
            "changed_by_admin_id",
        ),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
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
