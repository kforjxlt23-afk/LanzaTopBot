"""Motorcycle catalog models for D-087 Phase 2."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    false,
    text,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import CreatedAtMixin, TimestampMixin, UuidPkMixin
from app.db.types import money_type, uuid_type


class MotorcycleModel(UuidPkMixin, TimestampMixin, Base):
    """A motorcycle catalog model/card."""

    __tablename__ = "motorcycle_models"
    __table_args__ = (
        UniqueConstraint("model_key", name="uq_motorcycle_models_model_key"),
        UniqueConstraint("title", name="uq_motorcycle_models_title"),
        CheckConstraint(
            "hourly_price >= 0",
            name="ck_motorcycle_models_hourly_price_non_negative",
        ),
        CheckConstraint(
            "weekend_hourly_price >= 0",
            name="ck_motorcycle_models_weekend_hourly_price_non_negative",
        ),
    )

    model_key: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    power_hp: Mapped[int | None] = mapped_column(Integer, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    hourly_price: Mapped[Decimal] = mapped_column(money_type(), nullable=False)
    weekend_hourly_price: Mapped[Decimal | None] = mapped_column(
        money_type(),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )


class MotorcycleModelImage(UuidPkMixin, CreatedAtMixin, Base):
    """An image belonging to a motorcycle model.

    This table is the only source of catalog image metadata (D-087).
    """

    __tablename__ = "motorcycle_model_images"
    __table_args__ = (
        UniqueConstraint(
            "storage_key",
            name="uq_motorcycle_model_images_storage_key",
        ),
        Index(
            "uq_motorcycle_model_images_is_primary",
            "model_id",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
        Index("ix_motorcycle_model_images_model_id", "model_id"),
    )

    model_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("motorcycle_models.id", ondelete="NO ACTION"),
        nullable=False,
    )
    storage_key: Mapped[str] = mapped_column(Text, nullable=False)
    original_filename: Mapped[str | None] = mapped_column(Text, nullable=True)
    mime_type: Mapped[str | None] = mapped_column(Text, nullable=True)
    width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_primary: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=false(),
    )
    sort_order: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("0"),
    )


class MotorcycleUnit(UuidPkMixin, TimestampMixin, Base):
    """A physical motorcycle unit in the fleet."""

    __tablename__ = "motorcycle_units"
    __table_args__ = (
        UniqueConstraint("unit_code", name="uq_motorcycle_units_unit_code"),
        Index("ix_motorcycle_units_model_id", "model_id"),
    )

    model_id: Mapped[uuid.UUID] = mapped_column(
        uuid_type(),
        ForeignKey("motorcycle_models.id", ondelete="NO ACTION"),
        nullable=False,
    )
    unit_code: Mapped[str] = mapped_column(Text, nullable=False)
    internal_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )
    availability_status: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
