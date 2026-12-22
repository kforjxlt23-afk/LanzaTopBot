"""Unit tests for seed constants, descriptions and source assets."""

from __future__ import annotations

import json
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from app.db.seed.assets import (
    default_project_root,
    load_catalog_assets,
    read_webp_dimensions,
)
from app.db.seed.catalog import MODELS_SEED, UNITS_SEED
from app.db.seed.errors import AssetValidationError
from app.db.seed.locations import LOCATION_SEED
from app.db.seed.sources import SOURCES_SEED

PROJECT_ROOT = default_project_root()


def _confirmed_descriptions() -> dict[str, str]:
    context = (PROJECT_ROOT / "PROJECT_CONTEXT.md").read_text(encoding="utf-8")
    marker = "Карточки каталога и физические экземпляры"
    start = context.index(marker)
    section = context[start:]
    descriptions: dict[str, str] = {}
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            if descriptions:
                break
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 3 or cells[0] == "Модель":
            continue
        if set(cells[0]) <= {"-", ":", " "}:
            continue
        descriptions[cells[0]] = cells[2]
    return descriptions


def test_location_seed_matches_approved_values() -> None:
    assert LOCATION_SEED.code == "novo_mineevo"
    assert LOCATION_SEED.name == "Lanza Top — Новое Минеево"
    assert LOCATION_SEED.address_line == (
        "Московская область, Дмитровский муниципальный округ, "
        "территория объединения Новое Минеево, 142"
    )
    assert LOCATION_SEED.timezone == "Europe/Moscow"
    assert LOCATION_SEED.is_default is True


def test_sources_seed_matches_approved_order_and_values() -> None:
    assert [
        (source.code, source.title, source.sort_order)
        for source in SOURCES_SEED
    ] == [
        ("telegram", "Telegram", 0),
        ("phone", "Телефон", 1),
        ("whatsapp", "WhatsApp", 2),
        ("max", "MAX", 3),
        ("avito", "Avito", 4),
        ("website", "Сайт", 5),
        ("maps", "Карты", 6),
        ("other", "Другое", 7),
    ]
    for source in SOURCES_SEED:
        assert source.is_active is True
        assert source.deep_link_tag is None


def test_models_seed_matches_approved_catalog() -> None:
    by_key = {model.model_key: model for model in MODELS_SEED}
    assert set(by_key) == {
        "kews_k16",
        "kayo_k1_250mx",
        "hengjian_mt250_2t",
        "yamaha_wr250f",
        "sharmax_sport_190",
        "arctic_leopard_clouded_xe_pro_s_2026",
    }
    expected = {
        "kews_k16": ("Kews K16", 28, Decimal("2500.00"), None),
        "kayo_k1_250mx": ("Kayo K1 250MX", 21, Decimal("2000.00"), None),
        "hengjian_mt250_2t": (
            "Hengjian MT250 2T",
            31,
            Decimal("3500.00"),
            None,
        ),
        "yamaha_wr250f": ("Yamaha WR250F", 44, Decimal("3500.00"), None),
        "sharmax_sport_190": (
            "Pitbike Sharmax Sport 190",
            12,
            Decimal("1500.00"),
            Decimal("2000.00"),
        ),
        "arctic_leopard_clouded_xe_pro_s_2026": (
            "Arctic Leopard Clouded XE PRO S 2026",
            30,
            Decimal("4000.00"),
            None,
        ),
    }
    for key, model in by_key.items():
        title, power_hp, hourly, weekend = expected[key]
        assert model.title == title
        assert model.power_hp == power_hp
        assert model.hourly_price == hourly
        assert model.weekend_hourly_price == weekend
        assert model.is_active is True
        assert model.sort_order == 0

    weekend_models = [
        model.model_key
        for model in MODELS_SEED
        if model.weekend_hourly_price is not None
    ]
    assert weekend_models == ["sharmax_sport_190"]


def test_model_descriptions_are_verbatim_from_project_context_section_3_5() -> None:
    confirmed = _confirmed_descriptions()
    assert set(confirmed) == {model.title for model in MODELS_SEED}
    for model in MODELS_SEED:
        assert model.description == confirmed[model.title]


def test_image_storage_keys_are_explicit_and_approved() -> None:
    assert {model.model_key: model.storage_key for model in MODELS_SEED} == {
        "kews_k16": "catalog/kews-k16/main.webp",
        "kayo_k1_250mx": "catalog/kayo-k1-250mx/main.webp",
        "hengjian_mt250_2t": "catalog/hengjian-mt250-2t/main.webp",
        "yamaha_wr250f": "catalog/yamaha-wr250f/main.webp",
        "sharmax_sport_190": "catalog/sharmax-sport-190/main.webp",
        "arctic_leopard_clouded_xe_pro_s_2026": (
            "catalog/arctic-leopard-clouded-xe-pro-s-2026/main.webp"
        ),
    }


def test_units_seed_matches_approved_fleet() -> None:
    assert [
        (unit.unit_code, unit.model_key) for unit in UNITS_SEED
    ] == [
        ("KEWS-K16-01", "kews_k16"),
        ("KEWS-K16-02", "kews_k16"),
        ("KEWS-K16-03", "kews_k16"),
        ("KAYO-K1-250MX-01", "kayo_k1_250mx"),
        ("HENGJIAN-MT250-2T-01", "hengjian_mt250_2t"),
        ("YAMAHA-WR250F-01", "yamaha_wr250f"),
        ("SHARMAX-190-01", "sharmax_sport_190"),
        ("SHARMAX-190-02", "sharmax_sport_190"),
        (
            "ARCTIC-LEOPARD-XE-PRO-S-01",
            "arctic_leopard_clouded_xe_pro_s_2026",
        ),
    ]
    for unit in UNITS_SEED:
        assert unit.is_active is True
        assert unit.availability_status is None
        assert unit.internal_name is None
        assert unit.notes is None


def test_load_catalog_assets_reads_real_files_and_matches_manifest() -> None:
    assets = load_catalog_assets(PROJECT_ROOT)
    manifest = json.loads(
        (PROJECT_ROOT / "assets" / "catalog_images.json").read_text(
            encoding="utf-8"
        )
    )
    manifest_by_key = {entry["model_key"]: entry for entry in manifest["images"]}

    assert set(assets) == {model.model_key for model in MODELS_SEED}
    for model_key, asset in assets.items():
        entry = manifest_by_key[model_key]
        assert asset.original_filename == entry["source_file"]
        assert asset.mime_type == "image/webp"
        assert asset.sha256 == entry["sha256"]
        assert asset.source_path.is_file()
        assert (asset.width, asset.height) == (1400, 1000)
        assert (asset.width, asset.height) == (entry["width"], entry["height"])


def test_missing_catalog_image_is_rejected(tmp_path: Path) -> None:
    shutil.copytree(PROJECT_ROOT / "assets", tmp_path / "assets")
    (tmp_path / "assets" / "01_Kews_K16.webp").unlink()

    with pytest.raises(AssetValidationError, match="not found"):
        load_catalog_assets(tmp_path)


def test_corrupted_catalog_image_is_rejected_by_sha256(tmp_path: Path) -> None:
    shutil.copytree(PROJECT_ROOT / "assets", tmp_path / "assets")
    target = tmp_path / "assets" / "02_Kayo_K1_250MX.webp"
    data = bytearray(target.read_bytes())
    data[-1] ^= 0x01
    target.write_bytes(bytes(data))

    with pytest.raises(AssetValidationError, match="SHA-256 mismatch"):
        load_catalog_assets(tmp_path)


def test_manifest_dimension_mismatch_is_rejected(tmp_path: Path) -> None:
    shutil.copytree(PROJECT_ROOT / "assets", tmp_path / "assets")
    manifest_path = tmp_path / "assets" / "catalog_images.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["images"][0]["width"] = 999
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(AssetValidationError, match="Dimension mismatch"):
        load_catalog_assets(tmp_path)


def test_invalid_webp_bytes_are_rejected() -> None:
    with pytest.raises(AssetValidationError, match="not a RIFF/WebP"):
        read_webp_dimensions(b"not a webp file at all")
    with pytest.raises(AssetValidationError, match="too short"):
        read_webp_dimensions(b"short")
