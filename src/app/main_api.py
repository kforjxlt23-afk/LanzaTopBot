"""Entry point for the Lanza Top HTTP API."""

from __future__ import annotations

import uvicorn

from app.api.app import create_app
from app.config import DatabaseSettings, Settings

app = create_app(Settings.from_env(), DatabaseSettings.from_env())


def run() -> None:
    """Run the API with the configured host and port."""
    settings = app.state.settings
    uvicorn.run(app, host=settings.host, port=settings.port)


if __name__ == "__main__":
    run()
