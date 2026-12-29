"""Integration tests for the D-087 Phase 2 migration and PostgreSQL constraints."""

from __future__ import annotations

import asyncio
import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

pytestmark = pytest.mark.integration

PHASE2_TABLES = {
    "locations",
    "sources",
    "motorcycle_models",
    "motorcycle_model_images",
    "motorcycle_units",
}

PHASE3_TABLES = {"clients", "admin_users"}

PHASE4_TABLES = {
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
}

PHASE5_TABLES = {
    "bookings",
    "calendar_entries",
    "motorcycle_reservations",
    "booking_status_history",
}

PHASE6_TABLES = {
    "request_finance_history",
    "payments",
    "payment_history",
    "payment_refunds",
    "payment_refund_history",
    "receipts",
    "receipt_group_history",
}


def _fetchall(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> list[tuple]:
    async def fetch() -> list[tuple]:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.connect() as connection:
                result = await connection.execute(text(statement), params or {})
                return [tuple(row) for row in result]
        finally:
            await engine.dispose()

    return asyncio.run(fetch())


def _execute(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> None:
    async def run() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.begin() as connection:
                await connection.execute(text(statement), params or {})
        finally:
            await engine.dispose()

    asyncio.run(run())


def _expect_integrity_error(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> IntegrityError:
    async def run() -> IntegrityError:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            try:
                async with engine.begin() as connection:
                    await connection.execute(text(statement), params or {})
            except IntegrityError as exc:
                return exc
        finally:
            await engine.dispose()
        raise AssertionError(f"Expected IntegrityError for: {statement}")

    return asyncio.run(run())


def test_phase_2_tables_and_columns_exist(migrated_database_url: URL) -> None:
    tables = {
        row[0]
        for row in _fetchall(
            migrated_database_url,
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'",
        )
    }
    assert tables == (
        PHASE2_TABLES
        | PHASE3_TABLES
        | PHASE4_TABLES
        | PHASE5_TABLES
        | PHASE6_TABLES
        | {"alembic_version"}
    )

    columns = _fetchall(
        migrated_database_url,
        """
        SELECT table_name, column_name, data_type, is_nullable,
               numeric_precision, numeric_scale
        FROM information_schema.columns
        WHERE table_schema = 'public'
        """,
    )
    by_table: dict[str, dict[str, tuple]] = {}
    for row in columns:
        if row[0] in PHASE2_TABLES:
            by_table.setdefault(row[0], {})[row[1]] = row

    assert set(by_table["locations"]) == {
        "id",
        "code",
        "name",
        "address_line",
        "timezone",
        "is_default",
        "created_at",
        "updated_at",
    }
    assert set(by_table["sources"]) == {
        "id",
        "code",
        "title",
        "deep_link_tag",
        "sort_order",
        "is_active",
        "created_at",
        "updated_at",
    }
    assert set(by_table["motorcycle_models"]) == {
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
    }
    assert set(by_table["motorcycle_model_images"]) == {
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
    }
    assert set(by_table["motorcycle_units"]) == {
        "id",
        "model_id",
        "unit_code",
        "internal_name",
        "is_active",
        "availability_status",
        "notes",
        "created_at",
        "updated_at",
    }

    power = by_table["motorcycle_models"]["power_hp"]
    assert power[2] == "integer"
    assert power[3] == "YES"

    for price_name in ("hourly_price", "weekend_hourly_price"):
        price = by_table["motorcycle_models"][price_name]
        assert price[2] == "numeric"
        assert price[4] == 12
        assert price[5] == 2

    for table_name in ("motorcycle_model_images", "motorcycle_units"):
        model_id = by_table[table_name]["model_id"]
        assert model_id[2] == "uuid"
        assert model_id[3] == "NO"


def test_phase_2_constraints_indexes_and_fk_actions(migrated_database_url: URL) -> None:
    constraints = _fetchall(
        migrated_database_url,
        """
        SELECT conrelid::regclass::text, conname, contype, confdeltype
        FROM pg_constraint
        WHERE connamespace = 'public'::regnamespace
        """,
    )
    by_table: dict[str, dict[str, tuple[str, str | None]]] = {}
    for table, name, kind, delete_type in constraints:
        if table in PHASE2_TABLES:
            by_table.setdefault(table, {})[name] = (kind, delete_type)

    assert set(by_table["locations"]) == {
        "pk_locations",
        "uq_locations_code",
        "ck_locations_timezone_not_empty",
    }
    assert set(by_table["sources"]) == {
        "pk_sources",
        "uq_sources_code",
        "uq_sources_deep_link_tag",
    }
    assert set(by_table["motorcycle_models"]) == {
        "pk_motorcycle_models",
        "uq_motorcycle_models_model_key",
        "uq_motorcycle_models_title",
        "ck_motorcycle_models_hourly_price_non_negative",
        "ck_motorcycle_models_weekend_hourly_price_non_negative",
    }
    assert set(by_table["motorcycle_model_images"]) == {
        "pk_motorcycle_model_images",
        "fk_motorcycle_model_images_model_id_motorcycle_models",
        "uq_motorcycle_model_images_storage_key",
    }
    assert set(by_table["motorcycle_units"]) == {
        "pk_motorcycle_units",
        "fk_motorcycle_units_model_id_motorcycle_models",
        "uq_motorcycle_units_unit_code",
    }

    for fk_name in (
        "fk_motorcycle_model_images_model_id_motorcycle_models",
        "fk_motorcycle_units_model_id_motorcycle_models",
    ):
        table = (
            "motorcycle_model_images"
            if "images" in fk_name
            else "motorcycle_units"
        )
        kind, delete_type = by_table[table][fk_name]
        if isinstance(kind, bytes):
            kind = kind.decode()
        if isinstance(delete_type, bytes):
            delete_type = delete_type.decode()
        assert kind == "f"
        assert delete_type == "a"  # NO ACTION

    indexes = {
        (row[0], row[1]): row[2]
        for row in _fetchall(
            migrated_database_url,
            """
            SELECT tablename, indexname, indexdef
            FROM pg_indexes
            WHERE schemaname = 'public'
            """,
        )
        if row[0] in PHASE2_TABLES
    }
    expected_index_names = {
        ("locations", "uq_locations_is_default"),
        ("motorcycle_model_images", "uq_motorcycle_model_images_is_primary"),
        ("motorcycle_model_images", "ix_motorcycle_model_images_model_id"),
        ("motorcycle_units", "ix_motorcycle_units_model_id"),
    }
    for key in expected_index_names:
        assert key in indexes

    default_index = indexes[("locations", "uq_locations_is_default")]
    assert "UNIQUE INDEX" in default_index
    assert "WHERE is_default" in default_index
    primary_index = indexes[
        ("motorcycle_model_images", "uq_motorcycle_model_images_is_primary")
    ]
    assert "UNIQUE INDEX" in primary_index
    assert "WHERE is_primary" in primary_index
    for regular in (
        indexes[("motorcycle_model_images", "ix_motorcycle_model_images_model_id")],
        indexes[("motorcycle_units", "ix_motorcycle_units_model_id")],
    ):
        assert "UNIQUE" not in regular
        assert "WHERE" not in regular

    expected_all_indexes = expected_index_names | {
        ("locations", "pk_locations"),
        ("locations", "uq_locations_code"),
        ("sources", "pk_sources"),
        ("sources", "uq_sources_code"),
        ("sources", "uq_sources_deep_link_tag"),
        ("motorcycle_models", "pk_motorcycle_models"),
        ("motorcycle_models", "uq_motorcycle_models_model_key"),
        ("motorcycle_models", "uq_motorcycle_models_title"),
        ("motorcycle_model_images", "pk_motorcycle_model_images"),
        ("motorcycle_model_images", "uq_motorcycle_model_images_storage_key"),
        ("motorcycle_units", "pk_motorcycle_units"),
        ("motorcycle_units", "uq_motorcycle_units_unit_code"),
    }
    assert set(indexes) == expected_all_indexes


def test_check_unique_and_partial_unique_constraints(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    model_a = uuid.uuid4()
    model_b = uuid.uuid4()
    model_c = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO motorcycle_models
            (id, model_key, title, power_hp, description,
             hourly_price, weekend_hourly_price)
        VALUES
            (:id, 'model_a', 'Model A', 20, NULL, 1000.00, NULL)
        """,
        {"id": model_a},
    )
    _execute(
        url,
        """
        INSERT INTO motorcycle_models
            (id, model_key, title, power_hp, description,
             hourly_price, weekend_hourly_price)
        VALUES
            (:id, 'model_b', 'Model B', NULL, NULL, 0.00, 0.00)
        """,
        {"id": model_b},
    )
    _execute(
        url,
        """
        INSERT INTO motorcycle_models
            (id, model_key, title, hourly_price)
        VALUES (:id, 'model_c', 'Model C', 500.00)
        """,
        {"id": model_c},
    )

    # Non-negative prices: zero is allowed, negative values are rejected.
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_models
            (id, model_key, title, hourly_price)
        VALUES (:id, 'negative', 'Negative', -0.01)
        """,
        {"id": uuid.uuid4()},
    )
    assert "ck_motorcycle_models_hourly_price_non_negative" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_models
            (id, model_key, title, hourly_price, weekend_hourly_price)
        VALUES (:id, 'neg_weekend', 'Neg weekend', 100.00, -1.00)
        """,
        {"id": uuid.uuid4()},
    )
    assert "ck_motorcycle_models_weekend_hourly_price_non_negative" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_models
            (id, model_key, title, hourly_price)
        VALUES (:id, 'model_a', 'Another title', 100.00)
        """,
        {"id": uuid.uuid4()},
    )
    assert "uq_motorcycle_models_model_key" in str(exc)

    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_models
            (id, model_key, title, hourly_price)
        VALUES (:id, 'another_key', 'Model A', 100.00)
        """,
        {"id": uuid.uuid4()},
    )
    assert "uq_motorcycle_models_title" in str(exc)

    _execute(
        url,
        """
        INSERT INTO locations (id, code, name, address_line, timezone)
        VALUES (:id, 'first', 'First', 'Address', 'Europe/Moscow')
        """,
        {"id": uuid.uuid4()},
    )
    _execute(
        url,
        """
        INSERT INTO locations
            (id, code, name, address_line, timezone, is_default)
        VALUES (:id, 'default_loc', 'Default', 'Address', 'Europe/Moscow', true)
        """,
        {"id": uuid.uuid4()},
    )
    _execute(
        url,
        """
        INSERT INTO locations
            (id, code, name, address_line, timezone, is_default)
        VALUES (:id, 'other_non_default', 'Other', 'Address', 'Europe/Moscow', false)
        """,
        {"id": uuid.uuid4()},
    )
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO locations
            (id, code, name, address_line, timezone, is_default)
        VALUES (:id, 'second_default', 'Second', 'Address', 'Europe/Moscow', true)
        """,
        {"id": uuid.uuid4()},
    )
    assert "uq_locations_is_default" in str(exc)
    for empty_timezone in ("", "   "):
        exc = _expect_integrity_error(
            url,
            """
            INSERT INTO locations
                (id, code, name, address_line, timezone)
            VALUES (:id, :code, 'Bad tz', 'Address', :timezone)
            """,
            {
                "id": uuid.uuid4(),
                "code": f"bad_tz_{uuid.uuid4().hex[:8]}",
                "timezone": empty_timezone,
            },
        )
        assert "ck_locations_timezone_not_empty" in str(exc)

    for code in ("source_1", "source_2"):
        _execute(
            url,
            "INSERT INTO sources (id, code, title) VALUES (:id, :code, :title)",
            {"id": uuid.uuid4(), "code": code, "title": code},
        )
    _execute(
        url,
        """
        INSERT INTO sources (id, code, title, deep_link_tag)
        VALUES (:id, 'source_3', 'Source 3', 'tag-a')
        """,
        {"id": uuid.uuid4()},
    )
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO sources (id, code, title, deep_link_tag)
        VALUES (:id, 'source_4', 'Source 4', 'tag-a')
        """,
        {"id": uuid.uuid4()},
    )
    assert "uq_sources_deep_link_tag" in str(exc)
    exc = _expect_integrity_error(
        url,
        "INSERT INTO sources (id, code, title) VALUES (:id, 'source_1', 'Dup')",
        {"id": uuid.uuid4()},
    )
    assert "uq_sources_code" in str(exc)

    image_1 = uuid.uuid4()
    _execute(
        url,
        """
        INSERT INTO motorcycle_model_images
            (id, model_id, storage_key, is_primary)
        VALUES (:id, :model_id, 'catalog/a/main.webp', true)
        """,
        {"id": image_1, "model_id": model_a},
    )
    _execute(
        url,
        """
        INSERT INTO motorcycle_model_images
            (id, model_id, storage_key, is_primary)
        VALUES (:id, :model_id, 'catalog/a/extra.webp', false)
        """,
        {"id": uuid.uuid4(), "model_id": model_a},
    )
    _execute(
        url,
        """
        INSERT INTO motorcycle_model_images
            (id, model_id, storage_key, is_primary)
        VALUES (:id, :model_id, 'catalog/b/main.webp', true)
        """,
        {"id": uuid.uuid4(), "model_id": model_b},
    )
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_model_images
            (id, model_id, storage_key, is_primary)
        VALUES (:id, :model_id, 'catalog/a/second-primary.webp', true)
        """,
        {"id": uuid.uuid4(), "model_id": model_a},
    )
    assert "uq_motorcycle_model_images_is_primary" in str(exc)
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_model_images
            (id, model_id, storage_key, is_primary)
        VALUES (:id, :model_id, 'catalog/a/main.webp', false)
        """,
        {"id": uuid.uuid4(), "model_id": model_b},
    )
    assert "uq_motorcycle_model_images_storage_key" in str(exc)
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_model_images
            (id, model_id, storage_key)
        VALUES (:id, :model_id, 'catalog/missing/main.webp')
        """,
        {"id": uuid.uuid4(), "model_id": uuid.uuid4()},
    )
    assert "fk_motorcycle_model_images_model_id_motorcycle_models" in str(exc)

    _execute(
        url,
        """
        INSERT INTO motorcycle_units
            (id, model_id, unit_code)
        VALUES (:id, :model_id, 'UNIT-01')
        """,
        {"id": uuid.uuid4(), "model_id": model_c},
    )
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_units
            (id, model_id, unit_code)
        VALUES (:id, :model_id, 'UNIT-01')
        """,
        {"id": uuid.uuid4(), "model_id": model_c},
    )
    assert "uq_motorcycle_units_unit_code" in str(exc)
    exc = _expect_integrity_error(
        url,
        """
        INSERT INTO motorcycle_units
            (id, model_id, unit_code)
        VALUES (:id, :model_id, 'UNIT-MISSING')
        """,
        {"id": uuid.uuid4(), "model_id": uuid.uuid4()},
    )
    assert "fk_motorcycle_units_model_id_motorcycle_models" in str(exc)

    exc = _expect_integrity_error(
        url,
        "DELETE FROM motorcycle_models WHERE id = :id",
        {"id": model_a},
    )
    assert "fk_motorcycle_model_images_model_id_motorcycle_models" in str(exc)
    exc = _expect_integrity_error(
        url,
        "DELETE FROM motorcycle_models WHERE id = :id",
        {"id": model_c},
    )
    assert "fk_motorcycle_units_model_id_motorcycle_models" in str(exc)
