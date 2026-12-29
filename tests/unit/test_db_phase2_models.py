"""Unit tests for the five D-087 Phase 2 ORM tables."""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
)

import app.db.models  # noqa: F401
from app.db.base import Base
from app.db.constraints import validate_metadata_identifiers

PHASE2_TABLES = {
    "locations",
    "sources",
    "motorcycle_models",
    "motorcycle_model_images",
    "motorcycle_units",
}

EXPECTED_COLUMNS = {
    "locations": {
        "id",
        "code",
        "name",
        "address_line",
        "timezone",
        "is_default",
        "created_at",
        "updated_at",
    },
    "sources": {
        "id",
        "code",
        "title",
        "deep_link_tag",
        "sort_order",
        "is_active",
        "created_at",
        "updated_at",
    },
    "motorcycle_models": {
        "id",
        "model_key",
        "title",
        "power_hp",
        "description",
        "hourly_price",
        "weekend_hourly_price",
        "is_active",
        "sort_order",
        "created_at",
        "updated_at",
    },
    "motorcycle_model_images": {
        "id",
        "model_id",
        "storage_key",
        "original_filename",
        "mime_type",
        "width",
        "height",
        "is_primary",
        "sort_order",
        "created_at",
    },
    "motorcycle_units": {
        "id",
        "model_id",
        "unit_code",
        "internal_name",
        "is_active",
        "availability_status",
        "notes",
        "created_at",
        "updated_at",
    },
}


def _table(name: str):
    return Base.metadata.tables[name]


def test_metadata_has_exactly_twenty_eight_valid_tables() -> None:
    assert set(Base.metadata.tables) == PHASE2_TABLES | {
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
    assert len(Base.metadata.tables) == 28
    validate_metadata_identifiers(Base.metadata)


def test_column_sets_are_exact() -> None:
    for table_name, expected in EXPECTED_COLUMNS.items():
        assert set(_table(table_name).columns.keys()) == expected


def test_primary_keys_are_python_generated_uuids() -> None:
    for table_name in PHASE2_TABLES:
        table = _table(table_name)
        id_column = table.c.id
        assert isinstance(id_column.type, Uuid)
        assert id_column.primary_key is True
        assert id_column.nullable is False
        assert id_column.server_default is None
        assert id_column.default is not None


def test_timestamp_columns() -> None:
    for table_name, columns in EXPECTED_COLUMNS.items():
        table = _table(table_name)
        for column_name in ("created_at", "updated_at"):
            if column_name not in columns:
                continue
            column = table.c[column_name]
            assert isinstance(column.type, DateTime)
            assert column.type.timezone is True
            assert column.nullable is False
            assert column.server_default is not None


def test_locations_columns() -> None:
    table = _table("locations")
    for name in ("code", "name", "address_line", "timezone"):
        assert isinstance(table.c[name].type, Text)
        assert table.c[name].nullable is False
    assert isinstance(table.c.is_default.type, Boolean)
    assert table.c.is_default.nullable is False
    assert table.c.is_default.server_default is not None


def test_sources_columns() -> None:
    table = _table("sources")
    for name in ("code", "title"):
        assert isinstance(table.c[name].type, Text)
        assert table.c[name].nullable is False
    assert isinstance(table.c.deep_link_tag.type, Text)
    assert table.c.deep_link_tag.nullable is True
    assert isinstance(table.c.sort_order.type, Integer)
    assert table.c.sort_order.nullable is False
    assert isinstance(table.c.is_active.type, Boolean)
    assert table.c.is_active.nullable is False


def test_motorcycle_models_columns_and_money_types() -> None:
    table = _table("motorcycle_models")
    assert isinstance(table.c.model_key.type, Text)
    assert isinstance(table.c.title.type, Text)
    assert isinstance(table.c.description.type, Text)
    assert table.c.description.nullable is True

    assert type(table.c.power_hp.type) is Integer
    assert table.c.power_hp.nullable is True

    hourly = table.c.hourly_price
    assert isinstance(hourly.type, Numeric)
    assert (hourly.type.precision, hourly.type.scale) == (12, 2)
    assert hourly.type.asdecimal is True
    assert hourly.nullable is False

    weekend = table.c.weekend_hourly_price
    assert isinstance(weekend.type, Numeric)
    assert (weekend.type.precision, weekend.type.scale) == (12, 2)
    assert weekend.nullable is True

    assert isinstance(table.c.is_active.type, Boolean)
    assert isinstance(table.c.sort_order.type, Integer)


def test_catalog_image_and_unit_columns() -> None:
    images = _table("motorcycle_model_images")
    assert isinstance(images.c.model_id.type, Uuid)
    assert images.c.model_id.nullable is False
    assert images.c.storage_key.nullable is False
    for name in ("original_filename", "mime_type"):
        assert isinstance(images.c[name].type, Text)
        assert images.c[name].nullable is True
    for name in ("width", "height"):
        assert isinstance(images.c[name].type, Integer)
        assert images.c[name].nullable is True
    assert images.c.is_primary.nullable is False
    assert images.c.sort_order.nullable is False
    assert "image_path" not in images.c
    assert "file_id" not in images.c

    models = _table("motorcycle_models")
    assert "image_path" not in models.c
    assert "file_id" not in models.c

    units = _table("motorcycle_units")
    assert isinstance(units.c.model_id.type, Uuid)
    assert units.c.model_id.nullable is False
    assert units.c.unit_code.nullable is False
    assert units.c.internal_name.nullable is True
    assert units.c.availability_status.nullable is True
    assert units.c.notes.nullable is True
    assert units.c.is_active.nullable is False


def test_constraint_names() -> None:
    expected = {
        "locations": {
            "pk_locations",
            "uq_locations_code",
            "ck_locations_timezone_not_empty",
        },
        "sources": {
            "pk_sources",
            "uq_sources_code",
            "uq_sources_deep_link_tag",
        },
        "motorcycle_models": {
            "pk_motorcycle_models",
            "uq_motorcycle_models_model_key",
            "uq_motorcycle_models_title",
            "ck_motorcycle_models_hourly_price_non_negative",
            "ck_motorcycle_models_weekend_hourly_price_non_negative",
        },
        "motorcycle_model_images": {
            "pk_motorcycle_model_images",
            "fk_motorcycle_model_images_model_id_motorcycle_models",
            "uq_motorcycle_model_images_storage_key",
        },
        "motorcycle_units": {
            "pk_motorcycle_units",
            "fk_motorcycle_units_model_id_motorcycle_models",
            "uq_motorcycle_units_unit_code",
        },
    }
    for table_name, names in expected.items():
        table = _table(table_name)
        assert {constraint.name for constraint in table.constraints} == names


def test_foreign_keys_use_no_action() -> None:
    for table_name in ("motorcycle_model_images", "motorcycle_units"):
        table = _table(table_name)
        foreign_keys = list(table.foreign_keys)
        assert len(foreign_keys) == 1
        fk = foreign_keys[0]
        assert fk.column.table.name == "motorcycle_models"
        assert fk.column.name == "id"
        assert fk.ondelete == "NO ACTION"

        constraints = [
            c for c in table.constraints if isinstance(c, ForeignKeyConstraint)
        ]
        assert len(constraints) == 1
        assert constraints[0].ondelete == "NO ACTION"


def test_check_constraints_are_limited_to_approved_rules() -> None:
    locations_checks = [
        c for c in _table("locations").constraints if isinstance(c, CheckConstraint)
    ]
    assert len(locations_checks) == 1
    assert locations_checks[0].name == "ck_locations_timezone_not_empty"
    assert "timezone" in str(locations_checks[0].sqltext)

    assert not any(
        isinstance(c, CheckConstraint) for c in _table("sources").constraints
    )
    assert not any(
        isinstance(c, CheckConstraint) for c in _table("motorcycle_units").constraints
    )

    model_checks = {
        c.name: str(c.sqltext)
        for c in _table("motorcycle_models").constraints
        if isinstance(c, CheckConstraint)
    }
    assert set(model_checks) == {
        "ck_motorcycle_models_hourly_price_non_negative",
        "ck_motorcycle_models_weekend_hourly_price_non_negative",
    }
    assert "hourly_price >= 0" in model_checks[
        "ck_motorcycle_models_hourly_price_non_negative"
    ]
    assert "weekend_hourly_price >= 0" in model_checks[
        "ck_motorcycle_models_weekend_hourly_price_non_negative"
    ]
    for sqltext in model_checks.values():
        assert "sharmax" not in sqltext.lower()


def test_unique_constraints_include_deep_link_tag() -> None:
    sources = _table("sources")
    uniques = [
        tuple(column.name for column in c.columns)
        for c in sources.constraints
        if isinstance(c, UniqueConstraint)
    ]
    assert set(uniques) == {("code",), ("deep_link_tag",)}


def test_partial_unique_indexes_and_regular_indexes() -> None:
    locations = _table("locations")
    location_indexes = {index.name: index for index in locations.indexes}
    assert set(location_indexes) == {"uq_locations_is_default"}
    default_index = location_indexes["uq_locations_is_default"]
    assert isinstance(default_index, Index)
    assert default_index.unique is True
    assert default_index.dialect_options["postgresql"]["where"] is not None
    assert "is_default" in str(default_index.dialect_options["postgresql"]["where"])

    images = _table("motorcycle_model_images")
    image_indexes = {index.name: index for index in images.indexes}
    assert set(image_indexes) == {
        "uq_motorcycle_model_images_is_primary",
        "ix_motorcycle_model_images_model_id",
    }
    primary_index = image_indexes["uq_motorcycle_model_images_is_primary"]
    assert primary_index.unique is True
    assert [column.name for column in primary_index.columns] == ["model_id"]
    where = primary_index.dialect_options["postgresql"]["where"]
    assert where is not None
    assert "is_primary" in str(where)

    regular_image_index = image_indexes["ix_motorcycle_model_images_model_id"]
    assert regular_image_index.unique is False
    assert [column.name for column in regular_image_index.columns] == ["model_id"]

    units = _table("motorcycle_units")
    unit_indexes = {index.name: index for index in units.indexes}
    assert set(unit_indexes) == {"ix_motorcycle_units_model_id"}
    assert unit_indexes["ix_motorcycle_units_model_id"].unique is False
    assert [
        column.name for column in unit_indexes["ix_motorcycle_units_model_id"].columns
    ] == ["model_id"]

    assert _table("sources").indexes == set()
    assert _table("motorcycle_models").indexes == set()
