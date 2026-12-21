import asyncio

import httpx

from app.api.app import create_app
from app.config import DatabaseSettings, Settings


def _settings() -> Settings:
    return Settings(
        environment="test",
        log_level="CRITICAL",
        host="localhost",
        port=8000,
    )


def _unreachable_database() -> DatabaseSettings:
    return DatabaseSettings(
        host="127.0.0.1",
        port=1,
        name="lanzatop_unreachable",
        user="lanzatop",
        password="unused-password",
    )


def _request(method: str, path: str) -> httpx.Response:
    app = create_app(_settings())

    async def send() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            return await client.request(method, path)

    return asyncio.run(send())


def test_readiness_without_database_engine_returns_service_unavailable() -> None:
    response = _request("GET", "/health/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "database unavailable"}


def test_liveness_does_not_depend_on_database_configuration() -> None:
    response = _request("GET", "/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_readiness_reports_unavailable_when_database_is_unreachable() -> None:
    app = create_app(_settings(), _unreachable_database())

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            response = await client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "database unavailable"}
    assert app.state.db_engine is None


async def test_liveness_stays_ok_when_database_is_unreachable() -> None:
    app = create_app(_settings(), _unreachable_database())

    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
