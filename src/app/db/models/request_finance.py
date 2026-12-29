"""Request financial conditions model for D-087 Phase 4."""

from __future__ import annotations

from decimal import Decimal
import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, false, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import UpdatedAtMixin
from app.db.types import money_type, uuid_type


class RequestFinance(UpdatedAtMixin, Base):
    """Prepayment conditions for a request (one row per request)."""

    __tablename__ = "request_finance"
    __table_args__ = (
        CheckConstraint(
            "prepayment_amount >= 0",
            name="ck_request_finance_prepayment_amount_non_negative",
        ),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        primary_key=True,
    )
    prepayment_required: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=false(),
    )
    prepayment_amount: Mapped[Decimal] = mapped_column(
        money_type(),
        nullable=False,
        server_default=text("0"),
    )
