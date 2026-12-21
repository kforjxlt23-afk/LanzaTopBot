"""Integration tests for the async database connection and readiness check."""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL

from app.api.app import create_app
from app.config import DatabaseSettings, Settings
from app.db.session import create_db_engine, create_session_factory

pytestmark = pytest.mark.integration


def _database_settings(url: URL) -> DatabaseSettings:
    return DatabaseSettings(
        host=url.host or "",
        port=url.port or 5432,
        name=url.database or "",
        user=url.username or "",
        password=url.password or "",
    )


def _api_settings() -> Settings:
    return Settings(
        environment="test",
        log_level="CRITICAL",
        host="localhost",
        port=8000,
    )


async def test_engine_connects_to_temporary_database(migrated_database_url: URL) -> None:
    engine = create_db_engine(migrated_database_url)
    try:
        async with engine.connect() as connection:
            assert await connection.scalar(text("SELECT 1")) == 1
            assert await connection.scalar(text("SELECT current_database()")) == (
                migrated_database_url.database
            )
    finally:
        await engine.dispose()


async def test_session_factory_executes_query(migrated_database_url: URL) -> None:
    engine = create_db_engine(migrated_database_url)
    try:
        session_factory = create_session_factory(engine)
        async with session_factory() as session:
            assert await session.scalar(text("SELECT 1")) == 1
    finally:
        await engine.dispose()


async def test_readiness_reports_ok_when_database_is_available(
    migrated_database_url: URL,
) -> None:
    app = create_app(_api_settings(), _database_settings(migrated_database_url))

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            response = await client.get("/health/ready")

        assert app.state.db_engine is not None

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert app.state.db_engine is None
