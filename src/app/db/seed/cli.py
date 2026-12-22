"""Command-line entry point for ``python -m app.db.seed``."""

from __future__ import annotations

import asyncio
import sys

from app.config import DatabaseSettings
from app.db.seed.runner import SeedReport, run_seed
from app.db.session import create_db_engine, create_session_factory

TABLE_ORDER = (
    "locations",
    "sources",
    "motorcycle_models",
    "motorcycle_model_images",
    "motorcycle_units",
)


async def _execute_seed() -> SeedReport:
    settings = DatabaseSettings.from_env()
    engine = create_db_engine(settings.url())
    try:
        session_factory = create_session_factory(engine)
        return await run_seed(session_factory)
    finally:
        await engine.dispose()


def _format_report(report: SeedReport) -> str:
    lines = ["Seed completed successfully."]
    for table in TABLE_ORDER:
        lines.append(
            f"  {table}: created={report.created.get(table, 0)}, "
            f"skipped={report.skipped.get(table, 0)}"
        )
    return "\n".join(lines)


def main() -> int:
    try:
        report = asyncio.run(_execute_seed())
    except Exception as exc:  # noqa: BLE001 - CLI must fail cleanly and non-zero
        print(f"Seed failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    print(_format_report(report))
    return 0
