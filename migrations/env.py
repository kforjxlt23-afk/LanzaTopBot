"""Alembic environment for the Lanza Top database.

The connection URL is resolved in this order:

1. ``config.attributes["sqlalchemy_url"]`` set programmatically (tests pass a
   SQLAlchemy ``URL`` object here so no ConfigParser interpolation is involved);
2. ``sqlalchemy.url`` from the Alembic configuration;
3. ``DB_*`` environment settings through ``DatabaseSettings.from_env()``.

If none of the sources provide a URL the configuration error is raised instead
of falling back to an implicit default.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from alembic import context
from sqlalchemy import pool
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import create_async_engine

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from app.config import DatabaseSettings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db import models  # noqa: E402,F401
from app.db.constraints import validate_metadata_identifiers  # noqa: E402

config = context.config
target_metadata = Base.metadata
validate_metadata_identifiers(target_metadata)


def _normalize_url(value: object) -> str:
    """Return a full database URL string.

    ``str(URL)`` hides the password, so ``render_as_string`` is used explicitly.
    """
    if isinstance(value, URL):
        return value.render_as_string(hide_password=False)
    return str(value)


def _resolve_url() -> str:
    explicit = config.attributes.get("sqlalchemy_url")
    if explicit is not None:
        normalized = _normalize_url(explicit).strip()
        if normalized:
            return normalized

    configured = (config.get_main_option("sqlalchemy.url") or "").strip()
    if configured:
        return configured

    return _normalize_url(DatabaseSettings.from_env().url())


def run_migrations_offline() -> None:
    """Run migrations without a database connection."""
    context.configure(
        url=_resolve_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def _run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Run migrations using an async engine."""
    engine = create_async_engine(_resolve_url(), poolclass=pool.NullPool)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
