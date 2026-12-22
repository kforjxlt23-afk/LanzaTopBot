"""Domain-layer exceptions independent of database and transport layers."""

from __future__ import annotations


class DomainError(Exception):
    """Base class for domain-layer errors."""


class InvalidStatusTransition(DomainError):
    """Raised when a request status transition is not allowed by Q-R2."""

    def __init__(self, current: str, target: str) -> None:
        self.current = current
        self.target = target
        super().__init__(
            f"Request status transition is not allowed: {current} -> {target}"
        )
