"""Transactional, idempotent seed runner for D-087 Phase 2."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db.models.catalog import (
    MotorcycleModel,
    MotorcycleModelImage,
    MotorcycleUnit,
)
from app.db.models.location import Location
from app.db.models.source import Source
from app.db.seed.assets import CatalogImageAsset, load_catalog_assets
from app.db.seed.catalog import MODELS_SEED, UNITS_SEED
from app.db.seed.errors import SeedConflictError
from app.db.seed.locations import LOCATION_SEED
from app.db.seed.sources import SOURCES_SEED


@dataclass(slots=True)
class SeedReport:
    """Counts of created and skipped rows per table."""

    created: dict[str, int] = field(default_factory=dict)
    skipped: dict[str, int] = field(default_factory=dict)

    def add_created(self, table: str) -> None:
        self.created[table] = self.created.get(table, 0) + 1

    def add_skipped(self, table: str) -> None:
        self.skipped[table] = self.skipped.get(table, 0) + 1


def _format_value(value: object) -> str:
    return repr(value)


def _ensure_matches(
    *,
    table: str,
    key: str,
    row: object,
    expected: dict[str, object],
) -> None:
    differences: list[str] = []
    for field_name, expected_value in expected.items():
        actual_value = getattr(row, field_name)
        if actual_value != expected_value:
            differences.append(
                f"{field_name}: existing={_format_value(actual_value)}, "
                f"expected={_format_value(expected_value)}"
            )
    if differences:
        raise SeedConflictError(
            f"Existing {table} row {key} differs from seed data: "
            + "; ".join(differences)
        )


async def _flush(session: AsyncSession, *, context: str) -> None:
    try:
        await session.flush()
    except IntegrityError as exc:
        raise SeedConflictError(
            f"Database integrity conflict while inserting {context}: "
            f"{exc.orig}"
        ) from exc


async def _seed_location(session: AsyncSession, report: SeedReport) -> uuid.UUID:
    seed = LOCATION_SEED
    existing = await session.scalar(
        select(Location).where(Location.code == seed.code)
    )
    expected = {
        "code": seed.code,
        "name": seed.name,
        "address_line": seed.address_line,
        "timezone": seed.timezone,
        "is_default": seed.is_default,
    }
    if existing is not None:
        _ensure_matches(
            table="locations",
            key=f"code={seed.code!r}",
            row=existing,
            expected=expected,
        )
        report.add_skipped("locations")
        return existing.id

    if seed.is_default:
        default_location = await session.scalar(
            select(Location).where(Location.is_default.is_(True))
        )
        if default_location is not None:
            raise SeedConflictError(
                "Cannot insert locations code='novo_mineevo': partial unique "
                "index uq_locations_is_default is already occupied by "
                f"code={default_location.code!r}"
            )

    row = Location(**expected)
    session.add(row)
    await _flush(session, context=f"locations code={seed.code!r}")
    report.add_created("locations")
    return row.id


async def _seed_sources(session: AsyncSession, report: SeedReport) -> None:
    for seed in SOURCES_SEED:
        existing = await session.scalar(
            select(Source).where(Source.code == seed.code)
        )
        expected = {
            "code": seed.code,
            "title": seed.title,
            "deep_link_tag": seed.deep_link_tag,
            "sort_order": seed.sort_order,
            "is_active": seed.is_active,
        }
        if existing is not None:
            _ensure_matches(
                table="sources",
                key=f"code={seed.code!r}",
                row=existing,
                expected=expected,
            )
            report.add_skipped("sources")
            continue

        row = Source(**expected)
        session.add(row)
        await _flush(session, context=f"sources code={seed.code!r}")
        report.add_created("sources")


async def _seed_models(
    session: AsyncSession,
    report: SeedReport,
) -> dict[str, uuid.UUID]:
    model_ids: dict[str, uuid.UUID] = {}
    for seed in MODELS_SEED:
        existing = await session.scalar(
            select(MotorcycleModel).where(
                MotorcycleModel.model_key == seed.model_key
            )
        )
        expected = {
            "model_key": seed.model_key,
            "title": seed.title,
            "power_hp": seed.power_hp,
            "description": seed.description,
            "hourly_price": seed.hourly_price,
            "weekend_hourly_price": seed.weekend_hourly_price,
            "is_active": seed.is_active,
            "sort_order": seed.sort_order,
        }
        if existing is not None:
            _ensure_matches(
                table="motorcycle_models",
                key=f"model_key={seed.model_key!r}",
                row=existing,
                expected=expected,
            )
            model_ids[seed.model_key] = existing.id
            report.add_skipped("motorcycle_models")
            continue

        title_conflict = await session.scalar(
            select(MotorcycleModel).where(MotorcycleModel.title == seed.title)
        )
        if title_conflict is not None:
            raise SeedConflictError(
                "Cannot insert motorcycle_models "
                f"model_key={seed.model_key!r}: unique constraint "
                "uq_motorcycle_models_title conflict on title="
                f"{seed.title!r}, already used by "
                f"model_key={title_conflict.model_key!r}"
            )

        row = MotorcycleModel(**expected)
        session.add(row)
        await _flush(
            session,
            context=f"motorcycle_models model_key={seed.model_key!r}",
        )
        model_ids[seed.model_key] = row.id
        report.add_created("motorcycle_models")
    return model_ids


async def _seed_images(
    session: AsyncSession,
    report: SeedReport,
    model_ids: dict[str, uuid.UUID],
    assets: dict[str, CatalogImageAsset],
) -> None:
    for seed in MODELS_SEED:
        asset = assets[seed.model_key]
        model_id = model_ids[seed.model_key]
        existing = await session.scalar(
            select(MotorcycleModelImage).where(
                MotorcycleModelImage.storage_key == seed.storage_key
            )
        )
        expected = {
            "model_id": model_id,
            "storage_key": seed.storage_key,
            "original_filename": asset.original_filename,
            "mime_type": asset.mime_type,
            "width": asset.width,
            "height": asset.height,
            "is_primary": True,
            "sort_order": 0,
        }
        if existing is not None:
            _ensure_matches(
                table="motorcycle_model_images",
                key=f"storage_key={seed.storage_key!r}",
                row=existing,
                expected=expected,
            )
            report.add_skipped("motorcycle_model_images")
            continue

        primary_conflict = await session.scalar(
            select(MotorcycleModelImage).where(
                MotorcycleModelImage.model_id == model_id,
                MotorcycleModelImage.is_primary.is_(True),
            )
        )
        if primary_conflict is not None:
            raise SeedConflictError(
                "Cannot insert motorcycle_model_images "
                f"storage_key={seed.storage_key!r}: partial unique index "
                "uq_motorcycle_model_images_is_primary is already occupied "
                f"for model_key={seed.model_key!r} by "
                f"storage_key={primary_conflict.storage_key!r}"
            )

        row = MotorcycleModelImage(**expected)
        session.add(row)
        await _flush(
            session,
            context=f"motorcycle_model_images storage_key={seed.storage_key!r}",
        )
        report.add_created("motorcycle_model_images")


async def _seed_units(
    session: AsyncSession,
    report: SeedReport,
    model_ids: dict[str, uuid.UUID],
) -> None:
    for seed in UNITS_SEED:
        model_id = model_ids[seed.model_key]
        existing = await session.scalar(
            select(MotorcycleUnit).where(
                MotorcycleUnit.unit_code == seed.unit_code
            )
        )
        expected = {
            "model_id": model_id,
            "unit_code": seed.unit_code,
            "internal_name": seed.internal_name,
            "is_active": seed.is_active,
            "availability_status": seed.availability_status,
            "notes": seed.notes,
        }
        if existing is not None:
            _ensure_matches(
                table="motorcycle_units",
                key=f"unit_code={seed.unit_code!r}",
                row=existing,
                expected=expected,
            )
            report.add_skipped("motorcycle_units")
            continue

        row = MotorcycleUnit(**expected)
        session.add(row)
        await _flush(
            session,
            context=f"motorcycle_units unit_code={seed.unit_code!r}",
        )
        report.add_created("motorcycle_units")


async def seed_database(
    session: AsyncSession,
    *,
    project_root: Path | None = None,
) -> SeedReport:
    """Apply the approved seed within the caller's current transaction.

    Existing rows are never updated. A mismatch raises SeedConflictError; the
    caller must roll back the transaction.
    """
    assets = load_catalog_assets(project_root)
    report = SeedReport()

    await _seed_location(session, report)
    await _seed_sources(session, report)
    model_ids = await _seed_models(session, report)
    await _seed_images(session, report, model_ids, assets)
    await _seed_units(session, report, model_ids)

    return report


async def run_seed(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    project_root: Path | None = None,
) -> SeedReport:
    """Run the full seed in one transaction.

    Any exception rolls back every change made during this invocation.
    """
    async with session_factory() as session:
        async with session.begin():
            return await seed_database(session, project_root=project_root)
