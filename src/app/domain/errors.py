"""Domain-layer exceptions independent of database and transport layers."""

from __future__ import annotations


class DomainError(Exception):
    """Base class for domain-layer errors."""


class InvalidStatusTransition(DomainError):
    """Raised when a status transition is not allowed."""

    def __init__(
        self,
        current: str,
        target: str,
        *,
        entity: str = "Request",
    ) -> None:
        self.current = current
        self.target = target
        self.entity = entity
        super().__init__(
            f"{entity} status transition is not allowed: {current} -> {target}"
        )
