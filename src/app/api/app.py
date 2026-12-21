"""FastAPI application factory."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.config import DatabaseSettings, Settings
from app.db.session import create_db_engine
from app.logging import configure_logging

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    database_settings: DatabaseSettings | None = None,
) -> FastAPI:
    """Create and configure the HTTP application.

    Database settings are optional so the HTTP layer can be built without a
    database, for example in unit tests. When they are provided, the engine is
    created on startup and disposed on shutdown.
    """
    application_settings = settings if settings is not None else Settings.from_env()
    configure_logging(application_settings.log_level)

    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        engine = None
        if database_settings is not None:
            engine = create_db_engine(database_settings.url())
            application.state.db_engine = engine
            logger.info(
                "Database engine created: host=%s port=%s database=%s",
                database_settings.host,
                database_settings.port,
                database_settings.name,
            )
        try:
            yield
        finally:
            if engine is not None:
                application.state.db_engine = None
                await engine.dispose()
                logger.info("Database engine disposed")

    application = FastAPI(
        title="Lanza Top API",
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.settings = application_settings
    application.state.database_settings = database_settings
    application.include_router(health_router)

    logger.info(
        "Application configured: environment=%s host=%s port=%s",
        application_settings.environment,
        application_settings.host,
        application_settings.port,
    )
    return application
