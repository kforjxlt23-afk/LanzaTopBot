"""Health check endpoints."""

import asyncio
import logging
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import text

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/health", tags=["health"])

_READINESS_TIMEOUT_SECONDS = 2.0


class LivenessResponse(BaseModel):
    """Response returned when the API process is alive."""

    status: Literal["ok"] = "ok"


class ReadinessResponse(BaseModel):
    """Response returned when the API can reach its database."""

    status: Literal["ok"] = "ok"


@router.get(
    "/live",
    response_model=LivenessResponse,
    summary="Check that the API process is running",
)
async def live() -> LivenessResponse:
    """Return a successful response without checking external dependencies."""
    return LivenessResponse()


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={503: {"description": "Database is not available"}},
    summary="Check that the API can reach the database",
)
async def ready(request: Request) -> ReadinessResponse:
    """Run a lightweight database query and report readiness."""
    engine = getattr(request.app.state, "db_engine", None)
    if engine is None:
        raise HTTPException(status_code=503, detail="database unavailable")

    try:
        async with asyncio.timeout(_READINESS_TIMEOUT_SECONDS):
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
    except Exception as error:  # noqa: BLE001 - any failure means "not ready"
        logger.warning(
            "Database readiness check failed: %s",
            type(error).__name__,
        )
        raise HTTPException(status_code=503, detail="database unavailable") from error

    return ReadinessResponse()
