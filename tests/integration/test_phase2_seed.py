"""Integration tests for the D-087 Phase 2 seed command."""

from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import uuid
from collections import Counter
from pathlib import Path

import pytest
from sqlalchemy import select, text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.db.models.catalog import (
    MotorcycleModel,
    MotorcycleModelImage,
    MotorcycleUnit,
)
from app.db.models.location import Location
from app.db.models.source import Source
from app.db.seed.assets import load_catalog_assets
from app.db.seed.catalog import MODELS_SEED, UNITS_SEED
from app.db.seed.errors import SeedConflictError
from app.db.seed.locations import LOCATION_SEED
from app.db.seed.runner import SeedReport, run_seed
from app.db.seed.sources import SOURCES_SEED
from app.db.session import create_db_engine, create_session_factory

pytestmark = pytest.mark.integration

PROJECT_ROOT = Path(__file__).resolve().parents[2]


async def _run_seed(url: URL) -> SeedReport:
    engine = create_db_engine(url)
    try:
        session_factory = create_session_factory(engine)
        return await run_seed(session_factory, project_root=PROJECT_ROOT)
    finally:
        await engine.dispose()


async def _load_rows(url: URL) -> dict[str, list[object]]:
    engine = create_db_engine(url)
    try:
        session_factory = create_session_factory(engine)
        async with session_factory() as session:
            locations = list(
                await session.scalars(select(Location).order_by(Location.code))
            )
            sources = list(
                await session.scalars(select(Source).order_by(Source.sort_order))
            )
            models = list(
                await session.scalars(
                    select(MotorcycleModel).order_by(MotorcycleModel.model_key)
                )
            )
            images = list(
                await session.scalars(
                    select(MotorcycleModelImage).order_by(
                        MotorcycleModelImage.storage_key
                    )
                )
            )
            units = list(
                await session.scalars(
                    select(MotorcycleUnit).order_by(MotorcycleUnit.unit_code)
                )
            )
            return {
                "locations": locations,
                "sources": sources,
                "models": models,
                "images": images,
                "units": units,
            }
    finally:
        await engine.dispose()


def _snapshot(rows: dict[str, list[object]]) -> dict[str, list[tuple]]:
    def tuples(items: list[object]) -> list[tuple]:
        return [
            tuple(getattr(item, column.name) for column in item.__table__.columns)
            for item in items
        ]

    return {
        "locations": tuples(rows["locations"]),
        "sources": tuples(rows["sources"]),
        "models": tuples(rows["models"]),
        "images": tuples(rows["images"]),
        "units": tuples(rows["units"]),
    }


async def _execute(
    url: URL,
    statement: str,
    params: dict[str, object] | None = None,
) -> None:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.begin() as connection:
            await connection.execute(text(statement), params or {})
    finally:
        await engine.dispose()


def _expect_seed_conflict(url: URL) -> SeedConflictError:
    with pytest.raises(SeedConflictError) as excinfo:
        asyncio.run(_run_seed(url))
    return excinfo.value


def test_seed_creates_approved_data_and_repeat_run_is_idempotent(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    assets = load_catalog_assets(PROJECT_ROOT)

    first_report = asyncio.run(_run_seed(url))
    assert first_report.created == {
        "locations": 1,
        "sources": 8,
        "motorcycle_models": 6,
        "motorcycle_model_images": 6,
        "motorcycle_units": 9,
    }
    assert first_report.skipped == {}

    rows = asyncio.run(_load_rows(url))
    snapshot = _snapshot(rows)

    assert len(rows["locations"]) == 1
    location = rows["locations"][0]
    assert location.code == LOCATION_SEED.code
    assert location.name == LOCATION_SEED.name
    assert location.address_line == LOCATION_SEED.address_line
    assert location.timezone == LOCATION_SEED.timezone
    assert location.is_default is True

    assert [
        (source.code, source.title, source.sort_order)
        for source in rows["sources"]
    ] == [
        (seed.code, seed.title, seed.sort_order) for seed in SOURCES_SEED
    ]
    for source in rows["sources"]:
        assert source.is_active is True
        assert source.deep_link_tag is None

    models_by_key = {model.model_key: model for model in rows["models"]}
    assert set(models_by_key) == {seed.model_key for seed in MODELS_SEED}
    for seed in MODELS_SEED:
        model = models_by_key[seed.model_key]
        assert model.title == seed.title
        assert model.power_hp == seed.power_hp
        assert model.description == seed.description
        assert model.hourly_price == seed.hourly_price
        assert model.weekend_hourly_price == seed.weekend_hourly_price
        assert model.is_active is True
        assert model.sort_order == 0

    model_key_by_id = {model.id: model.model_key for model in rows["models"]}
    images_by_model_key = {
        model_key_by_id[image.model_id]: image for image in rows["images"]
    }
    assert len(rows["images"]) == 6
    for seed in MODELS_SEED:
        image = images_by_model_key[seed.model_key]
        asset = assets[seed.model_key]
        assert image.storage_key == seed.storage_key
        assert image.original_filename == asset.original_filename
        assert image.mime_type == "image/webp"
        assert (image.width, image.height) == (asset.width, asset.height)
        assert image.is_primary is True
        assert image.sort_order == 0

    unit_model_keys = {
        unit.unit_code: model_key_by_id[unit.model_id] for unit in rows["units"]
    }
    assert unit_model_keys == {
        seed.unit_code: seed.model_key for seed in UNITS_SEED
    }
    assert Counter(unit_model_keys.values()) == Counter(
        {
            "kews_k16": 3,
            "kayo_k1_250mx": 1,
            "hengjian_mt250_2t": 1,
            "yamaha_wr250f": 1,
            "sharmax_sport_190": 2,
            "arctic_leopard_clouded_xe_pro_s_2026": 1,
        }
    )
    for unit in rows["units"]:
        assert unit.is_active is True
        assert unit.availability_status is None
        assert unit.internal_name is None
        assert unit.notes is None

    second_report = asyncio.run(_run_seed(url))
    assert second_report.created == {}
    assert second_report.skipped == {
        "locations": 1,
        "sources": 8,
        "motorcycle_models": 6,
        "motorcycle_model_images": 6,
        "motorcycle_units": 9,
    }
    assert _snapshot(asyncio.run(_load_rows(url))) == snapshot


def test_seed_rolls_back_all_changes_when_existing_row_differs(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url

    asyncio.run(
        _execute(
            url,
            """
            INSERT INTO motorcycle_models
                (id, model_key, title, description, hourly_price)
            VALUES
                (:id, 'kews_k16', 'Kews K16', 'stale description', 999.00)
            """,
            {"id": uuid.uuid4()},
        )
    )

    error = _expect_seed_conflict(url)
    message = str(error)
    assert "Existing motorcycle_models row model_key='kews_k16' differs" in message
    assert "hourly_price" in message
    assert "description" in message

    rows = asyncio.run(_load_rows(url))
    assert len(rows["locations"]) == 0
    assert len(rows["sources"]) == 0
    assert len(rows["models"]) == 1
    assert rows["models"][0].description == "stale description"
    assert rows["models"][0].hourly_price == 999
    assert len(rows["images"]) == 0
    assert len(rows["units"]) == 0


def test_seed_reports_title_unique_conflict_and_rolls_back(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    asyncio.run(
        _execute(
            url,
            """
            INSERT INTO motorcycle_models
                (id, model_key, title, hourly_price)
            VALUES
                (:id, 'other_key', 'Kews K16', 1000.00)
            """,
            {"id": uuid.uuid4()},
        )
    )

    error = _expect_seed_conflict(url)
    message = str(error)
    assert "uq_motorcycle_models_title" in message
    assert "model_key='other_key'" in message
    assert "title='Kews K16'" in message

    rows = asyncio.run(_load_rows(url))
    assert len(rows["locations"]) == 0
    assert len(rows["sources"]) == 0
    assert len(rows["models"]) == 1
    assert rows["models"][0].model_key == "other_key"
    assert len(rows["images"]) == 0
    assert len(rows["units"]) == 0


def test_seed_reports_location_default_partial_unique_conflict(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    asyncio.run(
        _execute(
            url,
            """
            INSERT INTO locations
                (id, code, name, address_line, timezone, is_default)
            VALUES
                (:id, 'other_loc', 'Other', 'Address', 'Europe/Moscow', true)
            """,
            {"id": uuid.uuid4()},
        )
    )

    error = _expect_seed_conflict(url)
    message = str(error)
    assert "uq_locations_is_default" in message
    assert "other_loc" in message

    rows = asyncio.run(_load_rows(url))
    assert len(rows["locations"]) == 1
    assert rows["locations"][0].code == "other_loc"
    assert len(rows["sources"]) == 0


def test_seed_reports_image_primary_partial_unique_conflict_and_rolls_back(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    model_seed = MODELS_SEED[0]
    model_id = uuid.uuid4()
    asyncio.run(
        _execute(
            url,
            """
            INSERT INTO motorcycle_models
                (id, model_key, title, power_hp, description,
                 hourly_price, weekend_hourly_price, is_active, sort_order)
            VALUES
                (:id, :model_key, :title, :power_hp, :description,
                 :hourly_price, :weekend_hourly_price, :is_active, :sort_order)
            """,
            {
                "id": model_id,
                "model_key": model_seed.model_key,
                "title": model_seed.title,
                "power_hp": model_seed.power_hp,
                "description": model_seed.description,
                "hourly_price": model_seed.hourly_price,
                "weekend_hourly_price": model_seed.weekend_hourly_price,
                "is_active": model_seed.is_active,
                "sort_order": model_seed.sort_order,
            },
        )
    )
    asyncio.run(
        _execute(
            url,
            """
            INSERT INTO motorcycle_model_images
                (id, model_id, storage_key, original_filename,
                 mime_type, width, height, is_primary, sort_order)
            VALUES
                (:id, :model_id, 'catalog/other/main.webp', 'other.webp',
                 'image/webp', 10, 10, true, 0)
            """,
            {"id": uuid.uuid4(), "model_id": model_id},
        )
    )

    error = _expect_seed_conflict(url)
    message = str(error)
    assert "uq_motorcycle_model_images_is_primary" in message
    assert "catalog/other/main.webp" in message

    rows = asyncio.run(_load_rows(url))
    assert len(rows["locations"]) == 0
    assert len(rows["sources"]) == 0
    assert len(rows["models"]) == 1
    assert len(rows["images"]) == 1
    assert len(rows["units"]) == 0


def test_seed_reports_storage_key_conflict_without_overwriting(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    asyncio.run(_run_seed(url))

    asyncio.run(
        _execute(
            url,
            """
            UPDATE motorcycle_model_images
            SET model_id = (
                    SELECT id FROM motorcycle_models
                    WHERE model_key = 'kayo_k1_250mx'
                ),
                is_primary = false
            WHERE storage_key = 'catalog/kews-k16/main.webp'
            """,
        )
    )

    error = _expect_seed_conflict(url)
    message = str(error)
    assert "motorcycle_model_images" in message
    assert "catalog/kews-k16/main.webp" in message
    assert "model_id" in message

    rows = asyncio.run(_load_rows(url))
    model_key_by_id = {model.id: model.model_key for model in rows["models"]}
    image = next(
        image
        for image in rows["images"]
        if image.storage_key == "catalog/kews-k16/main.webp"
    )
    assert model_key_by_id[image.model_id] == "kayo_k1_250mx"
    assert image.is_primary is False


def test_cli_runs_from_project_root_on_windows(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    env = os.environ.copy()
    for name in (
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
    ):
        env.pop(name, None)
    env["DB_HOST"] = str(url.host)
    env["DB_PORT"] = str(url.port)
    env["DB_NAME"] = str(url.database)
    env["DB_USER"] = str(url.username)
    env["DB_PASSWORD"] = str(url.password)

    def run_cli() -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "app.db.seed"],
            cwd=PROJECT_ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )

    first = run_cli()
    assert first.returncode == 0, first.stderr
    assert "Seed completed successfully." in first.stdout
    assert "locations: created=1, skipped=0" in first.stdout
    assert "sources: created=8, skipped=0" in first.stdout
    assert "motorcycle_models: created=6, skipped=0" in first.stdout
    assert "motorcycle_model_images: created=6, skipped=0" in first.stdout
    assert "motorcycle_units: created=9, skipped=0" in first.stdout

    second = run_cli()
    assert second.returncode == 0, second.stderr
    assert "locations: created=0, skipped=1" in second.stdout
    assert "sources: created=0, skipped=8" in second.stdout
    assert "motorcycle_models: created=0, skipped=6" in second.stdout
    assert "motorcycle_model_images: created=0, skipped=6" in second.stdout
    assert "motorcycle_units: created=0, skipped=9" in second.stdout

    asyncio.run(
        _execute(
            url,
            """
            UPDATE motorcycle_models
            SET description = 'changed outside seed'
            WHERE model_key = 'kews_k16'
            """,
        )
    )
    failed = run_cli()
    assert failed.returncode != 0
    assert "Seed failed: SeedConflictError" in failed.stderr
    assert "motorcycle_models" in failed.stderr


def test_seed_reports_unit_code_conflict_without_overwriting(
    fresh_database_url: URL,
    upgrade_database,
) -> None:
    upgrade_database(fresh_database_url, "head")
    url = fresh_database_url
    asyncio.run(_run_seed(url))

    asyncio.run(
        _execute(
            url,
            """
            UPDATE motorcycle_units
            SET model_id = (
                    SELECT id FROM motorcycle_models
                    WHERE model_key = 'kayo_k1_250mx'
                )
            WHERE unit_code = 'KEWS-K16-01'
            """,
        )
    )

    error = _expect_seed_conflict(url)
    message = str(error)
    assert "motorcycle_units" in message
    assert "KEWS-K16-01" in message
    assert "model_id" in message

    rows = asyncio.run(_load_rows(url))
    model_key_by_id = {model.id: model.model_key for model in rows["models"]}
    unit = next(unit for unit in rows["units"] if unit.unit_code == "KEWS-K16-01")
    assert model_key_by_id[unit.model_id] == "kayo_k1_250mx"
