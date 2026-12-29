"""Unit tests for shared DB types and declarative mixins."""

from __future__ import annotations

import uuid

from sqlalchemy import Column, DateTime, Integer, MetaData, Table, Text, Uuid
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.schema import CreateTable

from app.db.base import NAMING_CONVENTION, Base
from app.db.mixins import (
    CreatedAtMixin,
    TimestampMixin,
    UpdatedAtMixin,
    UuidPkMixin,
)
from app.db.types import (
    MONEY_PRECISION,
    MONEY_SCALE,
    jsonb_type,
    money_type,
    timestamptz_type,
    tstzrange_type,
    uuid_type,
)


class LocalBase(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class DummyTimestamp(UuidPkMixin, TimestampMixin, LocalBase):
    __tablename__ = "dummy_timestamps"

    name: Mapped[str] = mapped_column(Text, nullable=False)


class DummyCreated(UuidPkMixin, CreatedAtMixin, LocalBase):
    __tablename__ = "dummy_created"

    name: Mapped[str] = mapped_column(Text, nullable=False)


def test_timestamp_mixin_inherits_both_parts_without_redeclaring() -> None:
    assert issubclass(TimestampMixin, CreatedAtMixin)
    assert issubclass(TimestampMixin, UpdatedAtMixin)
    assert "created_at" not in TimestampMixin.__dict__
    assert "updated_at" not in TimestampMixin.__dict__
    assert "created_at" in CreatedAtMixin.__dict__
    assert "updated_at" in UpdatedAtMixin.__dict__


def test_timestamp_mixin_columns_are_not_duplicated() -> None:
    columns = DummyTimestamp.__table__.columns

    assert set(columns.keys()) == {"id", "created_at", "updated_at", "name"}
    assert sum(1 for column in columns if column.name == "created_at") == 1
    assert sum(1 for column in columns if column.name == "updated_at") == 1


def test_created_at_mixin_does_not_add_updated_at() -> None:
    columns = DummyCreated.__table__.columns

    assert set(columns.keys()) == {"id", "created_at", "name"}
    assert "updated_at" not in columns


def test_uuid_pk_uses_python_default_only() -> None:
    column = DummyTimestamp.__table__.c.id

    assert isinstance(column.type, Uuid)
    assert column.type.as_uuid is True
    assert column.primary_key is True
    assert column.server_default is None
    assert column.default is not None
    assert column.default.is_callable is True
    generated = column.default.arg(None)
    assert isinstance(generated, uuid.UUID)


def test_timestamp_columns_use_approved_defaults() -> None:
    created_at = DummyTimestamp.__table__.c.created_at
    updated_at = DummyTimestamp.__table__.c.updated_at

    assert isinstance(created_at.type, DateTime)
    assert created_at.type.timezone is True
    assert created_at.nullable is False
    assert created_at.server_default is not None
    assert created_at.onupdate is None

    assert isinstance(updated_at.type, DateTime)
    assert updated_at.type.timezone is True
    assert updated_at.nullable is False
    assert updated_at.server_default is not None
    assert updated_at.onupdate is not None


def test_mixin_table_ddl_uses_postgresql_types() -> None:
    ddl = str(
        CreateTable(DummyTimestamp.__table__).compile(dialect=postgresql.dialect())
    )

    assert "UUID" in ddl
    assert "TIMESTAMP WITH TIME ZONE" in ddl
    assert "DEFAULT now()" in ddl
    assert "SERIAL" not in ddl
    assert "CREATE TYPE" not in ddl


def test_shared_type_factories_compile_to_postgresql_types() -> None:
    metadata = MetaData()
    table = Table(
        "type_probe",
        metadata,
        Column("id", uuid_type()),
        Column("created_at", timestamptz_type()),
        Column("amount", money_type()),
        Column("payload", jsonb_type()),
        Column("period", tstzrange_type()),
        Column("seq", Integer),
    )

    ddl = str(CreateTable(table).compile(dialect=postgresql.dialect()))

    assert "UUID" in ddl
    assert "TIMESTAMP WITH TIME ZONE" in ddl
    assert "NUMERIC(12, 2)" in ddl
    assert "JSONB" in ddl
    assert "TSTZRANGE" in ddl
    assert "SERIAL" not in ddl
    assert "CREATE TYPE" not in ddl


def test_money_type_factory_parameters() -> None:
    column_type = money_type()

    assert column_type.precision == MONEY_PRECISION == 12
    assert column_type.scale == MONEY_SCALE == 2
    assert column_type.asdecimal is True


def test_local_test_base_does_not_pollute_global_base() -> None:
    import app.db.models  # noqa: F401

    assert LocalBase.metadata is not Base.metadata
    assert set(Base.metadata.tables) == {
        "locations",
        "sources",
        "motorcycle_models",
        "motorcycle_model_images",
        "motorcycle_units",
        "clients",
        "admin_users",
        "request_number_sequences",
        "requests",
        "request_drafts",
        "enduro_details",
        "service_details",
        "request_participants",
        "request_motorcycles",
        "request_price_lines",
        "request_finance",
        "request_status_history",
        "bookings",
        "calendar_entries",
        "motorcycle_reservations",
        "booking_status_history",
        "request_finance_history",
        "payments",
        "payment_history",
        "payment_refunds",
        "payment_refund_history",
        "receipts",
        "receipt_group_history",
    }
    assert "request_payment_summary" not in Base.metadata.tables
    assert "dummy_timestamps" not in Base.metadata.tables
    assert "dummy_created" not in Base.metadata.tables
