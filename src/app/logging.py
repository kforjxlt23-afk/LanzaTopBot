"""Application logging configuration."""

from __future__ import annotations

import logging
import sys
from typing import Final, TextIO

_LOG_FORMAT: Final = "%(asctime)s %(levelname)s %(name)s %(message)s"
_DATE_FORMAT: Final = "%Y-%m-%dT%H:%M:%S%z"


def configure_logging(
    level: str,
    *,
    stream: TextIO | None = None,
) -> None:
    """Configure root logging for the application.

    Logs are written to stdout so a container runtime can collect them. Existing
    root handlers are replaced to avoid duplicate records when the application
    factory is called more than once.
    """
    handler = logging.StreamHandler(stream if stream is not None else sys.stdout)
    handler.setFormatter(logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT))

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(level.upper())
