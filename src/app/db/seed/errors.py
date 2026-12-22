"""Errors raised by the D-087 Phase 2 seed command."""

from __future__ import annotations


class SeedError(Exception):
    """Base error for seed failures."""


class SeedConflictError(SeedError):
    """Existing data conflicts with the approved seed specification."""


class AssetValidationError(SeedError):
    """A seed source asset is missing, corrupted or inconsistent."""
