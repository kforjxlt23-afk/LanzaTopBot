import asyncio

import httpx

from app.api.app import create_app
from app.config import Settings


def _settings() -> Settings:
    return Settings(
        environment="test",
        log_level="CRITICAL",
        host="localhost",
        port=8000,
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


def test_liveness_returns_ok() -> None:
    response = _request("GET", "/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["content-type"].startswith("application/json")


def test_liveness_does_not_accept_other_methods() -> None:
    response = _request("POST", "/health/live")

    assert response.status_code == 405


def test_unknown_route_returns_not_found() -> None:
    response = _request("GET", "/health/unknown")

    assert response.status_code == 404
