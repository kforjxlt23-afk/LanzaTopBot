"""Approved initial location seed data for D-087 Phase 2."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class LocationSeed:
    code: str
    name: str
    address_line: str
    timezone: str
    is_default: bool


LOCATION_SEED = LocationSeed(
    code="novo_mineevo",
    name="Lanza Top — Новое Минеево",
    address_line=(
        "Московская область, Дмитровский муниципальный округ, "
        "территория объединения Новое Минеево, 142"
    ),
    timezone="Europe/Moscow",
    is_default=True,
)
