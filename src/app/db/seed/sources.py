"""Approved initial request source seed data for D-087 Phase 2."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SourceSeed:
    code: str
    title: str
    sort_order: int
    is_active: bool = True
    deep_link_tag: str | None = None


SOURCES_SEED: tuple[SourceSeed, ...] = (
    SourceSeed(code="telegram", title="Telegram", sort_order=0),
    SourceSeed(code="phone", title="Телефон", sort_order=1),
    SourceSeed(code="whatsapp", title="WhatsApp", sort_order=2),
    SourceSeed(code="max", title="MAX", sort_order=3),
    SourceSeed(code="avito", title="Avito", sort_order=4),
    SourceSeed(code="website", title="Сайт", sort_order=5),
    SourceSeed(code="maps", title="Карты", sort_order=6),
    SourceSeed(code="other", title="Другое", sort_order=7),
)
