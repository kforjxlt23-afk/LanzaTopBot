"""Environment-based application configuration."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Final

from sqlalchemy.engine import URL


class ConfigurationError(ValueError):
    """Raised when required environment configuration is missing or invalid."""


_VALID_ENVIRONMENTS: Final = frozenset({"development", "test", "production"})
_VALID_LOG_LEVELS: Final = frozenset(
    {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}
)
_DEFAULT_LOG_LEVEL: Final = "INFO"
_DEFAULT_HOST: Final = "localhost"
_DEFAULT_PORT: Final = 8000
_DEFAULT_DB_HOST: Final = "localhost"
_DEFAULT_DB_PORT: Final = 5432
_POSTGRES_ASYNC_DRIVER: Final = "postgresql+asyncpg"


@dataclass(frozen=True, slots=True)
class Settings:
    """Validated application settings.

    Values are read from the process environment. Error messages identify the
    variable but never include its raw value, so future secret-bearing settings
    are not exposed through validation errors or logs.
    """

    environment: str
    log_level: str
    host: str
    port: int

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        """Build settings from an environment mapping.

        Passing an explicit mapping is supported for tests and does not mutate
        the process environment.
        """
        values = os.environ if environ is None else environ

        environment = _read_required(values, "APP_ENV").lower()
        if environment not in _VALID_ENVIRONMENTS:
            allowed = ", ".join(sorted(_VALID_ENVIRONMENTS))
            raise ConfigurationError(f"APP_ENV must be one of: {allowed}")

        log_level = values.get("APP_LOG_LEVEL", _DEFAULT_LOG_LEVEL).strip().upper()
        if log_level not in _VALID_LOG_LEVELS:
            allowed = ", ".join(sorted(_VALID_LOG_LEVELS))
            raise ConfigurationError(f"APP_LOG_LEVEL must be one of: {allowed}")

        host = values.get("APP_HOST", _DEFAULT_HOST).strip()
        if not host:
            raise ConfigurationError("APP_HOST must not be empty")
        if "://" in host or "/" in host or any(char.isspace() for char in host):
            raise ConfigurationError(
                "APP_HOST must be a host name or address without a scheme or path"
            )

        raw_port = values.get("APP_PORT", str(_DEFAULT_PORT)).strip()
        try:
            port = int(raw_port)
        except ValueError:
            raise ConfigurationError("APP_PORT must be an integer") from None
        if not 1 <= port <= 65535:
            raise ConfigurationError("APP_PORT must be between 1 and 65535")

        return cls(
            environment=environment,
            log_level=log_level,
            host=host,
            port=port,
        )


@dataclass(frozen=True, slots=True)
class DatabaseSettings:
    """Validated PostgreSQL connection settings.

    The password is excluded from the representation and is never included in
    validation errors. The connection URL is built with SQLAlchemy's ``URL``
    object so special characters such as ``%`` are escaped correctly instead of
    being interpreted by the URL or config parsers.
    """

    host: str
    port: int
    name: str
    user: str
    password: str = field(repr=False)

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> DatabaseSettings:
        """Build database settings from an environment mapping."""
        values = os.environ if environ is None else environ

        host = values.get("DB_HOST", _DEFAULT_DB_HOST).strip()
        if not host:
            raise ConfigurationError("DB_HOST must not be empty")
        if "://" in host or "/" in host or any(char.isspace() for char in host):
            raise ConfigurationError(
                "DB_HOST must be a host name or address without a scheme or path"
            )

        raw_port = values.get("DB_PORT", str(_DEFAULT_DB_PORT)).strip()
        try:
            port = int(raw_port)
        except ValueError:
            raise ConfigurationError("DB_PORT must be an integer") from None
        if not 1 <= port <= 65535:
            raise ConfigurationError("DB_PORT must be between 1 and 65535")

        return cls(
            host=host,
            port=port,
            name=_read_required(values, "DB_NAME"),
            user=_read_required(values, "DB_USER"),
            password=_read_secret(values, "DB_PASSWORD"),
        )

    def url(self) -> URL:
        """Return the async SQLAlchemy URL for this database."""
        return URL.create(
            _POSTGRES_ASYNC_DRIVER,
            username=self.user,
            password=self.password,
            host=self.host,
            port=self.port,
            database=self.name,
        )


def _read_required(values: Mapping[str, str], name: str) -> str:
    value = values.get(name, "").strip()
    if not value:
        raise ConfigurationError(f"{name} is required")
    return value


def _read_secret(values: Mapping[str, str], name: str) -> str:
    value = values.get(name, "")
    if not value.strip():
        raise ConfigurationError(f"{name} is required")
    return value
