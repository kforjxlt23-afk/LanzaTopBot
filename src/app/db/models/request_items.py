"""Request participant, motorcycle and price-line models for D-087 Phase 4."""

from __future__ import annotations

from decimal import Decimal
import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    false,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.constraints import check_in
from app.db.mixins import UuidPkMixin
from app.db.types import money_type, uuid_type
from app.domain.statuses import BikeSource


class RequestParticipant(UuidPkMixin, Base):
    """A participant of an enduro request."""

    __tablename__ = "request_participants"
    __table_args__ = (
        UniqueConstraint(
            "request_id",
            "seq",
            name="uq_request_participants_request_id_seq",
        ),
        check_in(
            "bike_source",
            BikeSource,
            table="request_participants",
            rule="bike_source",
        ),
        CheckConstraint(
            "bike_source <> 'company' OR motorcycle_model_id IS NOT NULL",
            name="ck_request_participants_company_requires_model",
        ),
        Index(
            "ix_request_participants_motorcycle_model_id",
            "motorcycle_model_id",
        ),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        nullable=False,
    )
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    bike_source: Mapped[str] = mapped_column(Text, nullable=False)
    motorcycle_model_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("motorcycle_models.id", ondelete="NO ACTION"),
        nullable=True,
    )
    boot_size: Mapped[str | None] = mapped_column(Text, nullable=True)
    helmet_size: Mapped[str | None] = mapped_column(Text, nullable=True)
    jersey_size: Mapped[str | None] = mapped_column(Text, nullable=True)
    pants_size: Mapped[str | None] = mapped_column(Text, nullable=True)
    glove_size: Mapped[str | None] = mapped_column(Text, nullable=True)


class RequestMotorcycle(UuidPkMixin, Base):
    """An aggregated company-motorcycle line of a request."""

    __tablename__ = "request_motorcycles"
    __table_args__ = (
        UniqueConstraint(
            "request_id",
            "model_id",
            name="uq_request_motorcycles_request_id_model_id",
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_request_motorcycles_quantity_positive",
        ),
        CheckConstraint(
            "hours > 0",
            name="ck_request_motorcycles_hours_positive",
        ),
        CheckConstraint(
            "unit_price_snapshot >= 0",
            name="ck_request_motorcycles_unit_price_snapshot_non_negative",
        ),
        CheckConstraint(
            "line_total >= 0",
            name="ck_request_motorcycles_line_total_non_negative",
        ),
        Index("ix_request_motorcycles_model_id", "model_id"),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        nullable=False,
    )
    model_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("motorcycle_models.id", ondelete="NO ACTION"),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    hours: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price_snapshot: Mapped[Decimal] = mapped_column(
        money_type(),
        nullable=False,
    )
    weekend_applied: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=false(),
    )
    line_total: Mapped[Decimal] = mapped_column(money_type(), nullable=False)


class RequestPriceLine(UuidPkMixin, Base):
    """A line item in a request price calculation."""

    __tablename__ = "request_price_lines"
    __table_args__ = (
        CheckConstraint(
            "quantity > 0",
            name="ck_request_price_lines_quantity_positive",
        ),
        CheckConstraint(
            "hours IS NULL OR hours > 0",
            name="ck_request_price_lines_hours_positive",
        ),
        CheckConstraint(
            "unit_price >= 0",
            name="ck_request_price_lines_unit_price_non_negative",
        ),
        CheckConstraint(
            "amount >= 0",
            name="ck_request_price_lines_amount_non_negative",
        ),
        Index("ix_request_price_lines_request_id", "request_id"),
        Index("ix_request_price_lines_model_id", "model_id"),
    )

    request_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("requests.id", ondelete="NO ACTION"),
        nullable=False,
    )
    line_type: Mapped[str] = mapped_column(Text, nullable=False)
    model_id: Mapped[uuid.UUID | None] = mapped_column(
        uuid_type(),
        ForeignKey("motorcycle_models.id", ondelete="NO ACTION"),
        nullable=True,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    quantity: Mapped[Decimal] = mapped_column(
        Numeric(12, 2, asdecimal=True),
        nullable=False,
    )
    hours: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2, asdecimal=True),
        nullable=True,
    )
    unit_price: Mapped[Decimal] = mapped_column(money_type(), nullable=False)
    amount: Mapped[Decimal] = mapped_column(money_type(), nullable=False)
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )
