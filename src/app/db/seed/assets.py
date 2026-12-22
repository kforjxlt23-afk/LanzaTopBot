"""Validation and WebP dimension parsing for catalog seed assets."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.db.seed.catalog import MODELS_SEED, UNITS_SEED
from app.db.seed.errors import AssetValidationError


@dataclass(frozen=True, slots=True)
class CatalogImageAsset:
    """Validated initial image for one catalog model."""

    model_key: str
    original_filename: str
    source_path: Path
    mime_type: str
    width: int
    height: int
    sha256: str
    physical_units_count: int


def default_project_root() -> Path:
    """Return the repository root relative to this module."""
    return Path(__file__).resolve().parents[4]


def _manifest_path(project_root: Path) -> Path:
    return project_root / "assets" / "catalog_images.json"


def _read_webp_dimensions(data: bytes, *, source_name: str) -> tuple[int, int]:
    if len(data) < 12:
        raise AssetValidationError(f"{source_name}: file is too short to be WebP")
    if data[0:4] != b"RIFF" or data[8:12] != b"WEBP":
        raise AssetValidationError(f"{source_name}: not a RIFF/WebP file")

    riff_size = int.from_bytes(data[4:8], "little")
    riff_end = riff_size + 8
    if riff_end > len(data) or riff_end < 20:
        raise AssetValidationError(f"{source_name}: invalid RIFF size")

    position = 12
    while position + 8 <= riff_end:
        fourcc = data[position : position + 4]
        chunk_size = int.from_bytes(data[position + 4 : position + 8], "little")
        payload_start = position + 8
        payload_end = payload_start + chunk_size
        if payload_end > riff_end:
            raise AssetValidationError(
                f"{source_name}: truncated WebP chunk {fourcc!r}"
            )
        payload = data[payload_start:payload_end]

        if fourcc == b"VP8X":
            if chunk_size < 10:
                raise AssetValidationError(
                    f"{source_name}: truncated VP8X header"
                )
            width = int.from_bytes(payload[4:7], "little") + 1
            height = int.from_bytes(payload[7:10], "little") + 1
            return _validated_dimensions(width, height, source_name)

        if fourcc == b"VP8 ":
            if chunk_size < 10 or payload[3:6] != b"\x9d\x01\x2a":
                raise AssetValidationError(
                    f"{source_name}: invalid VP8 frame header"
                )
            width = int.from_bytes(payload[6:8], "little") & 0x3FFF
            height = int.from_bytes(payload[8:10], "little") & 0x3FFF
            return _validated_dimensions(width, height, source_name)

        if fourcc == b"VP8L":
            if chunk_size < 5 or payload[0] != 0x2F:
                raise AssetValidationError(
                    f"{source_name}: invalid VP8L header"
                )
            bits = int.from_bytes(payload[1:5], "little")
            width = (bits & 0x3FFF) + 1
            height = ((bits >> 14) & 0x3FFF) + 1
            return _validated_dimensions(width, height, source_name)

        position = payload_end + (chunk_size & 1)

    raise AssetValidationError(f"{source_name}: no WebP image header found")


def _validated_dimensions(width: int, height: int, source_name: str) -> tuple[int, int]:
    if width <= 0 or height <= 0:
        raise AssetValidationError(
            f"{source_name}: invalid WebP dimensions {width}x{height}"
        )
    return width, height


def read_webp_dimensions(data: bytes) -> tuple[int, int]:
    """Read actual width and height from a WebP byte string."""
    return _read_webp_dimensions(data, source_name="<bytes>")


def _require_str(entry: dict[str, Any], field: str, *, model_key: str) -> str:
    value = entry.get(field)
    if not isinstance(value, str) or not value.strip():
        raise AssetValidationError(
            f"catalog_images.json: {model_key!r} has invalid {field!r}"
        )
    return value


def _require_int(entry: dict[str, Any], field: str, *, model_key: str) -> int:
    value = entry.get(field)
    if not isinstance(value, int) or isinstance(value, bool):
        raise AssetValidationError(
            f"catalog_images.json: {model_key!r} has invalid {field!r}"
        )
    return value


def load_catalog_assets(
    project_root: Path | None = None,
) -> dict[str, CatalogImageAsset]:
    """Load, verify and parse the six approved catalog source images.

    The manifest supplies SHA-256 checksums and source filenames. Width and
    height are read from the actual WebP bytes and must agree with the manifest.
    """
    root = default_project_root() if project_root is None else project_root
    manifest_path = _manifest_path(root)
    if not manifest_path.is_file():
        raise AssetValidationError(f"Manifest not found: {manifest_path}")

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise AssetValidationError(
            f"Cannot read catalog manifest {manifest_path}: {exc}"
        ) from exc

    if not isinstance(manifest, dict):
        raise AssetValidationError("catalog_images.json must contain an object")
    if manifest.get("schema_version") != 1:
        raise AssetValidationError("catalog_images.json: unsupported schema_version")
    if manifest.get("reference_collage_is_catalog_image") is not False:
        raise AssetValidationError(
            "catalog_images.json: reference collage must not be a catalog image"
        )

    images = manifest.get("images")
    if not isinstance(images, list):
        raise AssetValidationError("catalog_images.json: 'images' must be a list")

    models_by_key = {model.model_key: model for model in MODELS_SEED}
    units_per_model: dict[str, int] = {}
    for unit in UNITS_SEED:
        units_per_model[unit.model_key] = units_per_model.get(unit.model_key, 0) + 1

    assets: dict[str, CatalogImageAsset] = {}
    for raw_entry in images:
        if not isinstance(raw_entry, dict):
            raise AssetValidationError(
                "catalog_images.json: every image entry must be an object"
            )
        model_key = _require_str(raw_entry, "model_key", model_key="<entry>")
        if model_key in assets:
            raise AssetValidationError(
                f"catalog_images.json: duplicate model_key {model_key!r}"
            )
        model = models_by_key.get(model_key)
        if model is None:
            raise AssetValidationError(
                f"catalog_images.json: unknown model_key {model_key!r}"
            )

        model_title = _require_str(raw_entry, "model_title", model_key=model_key)
        if model_title != model.title:
            raise AssetValidationError(
                f"catalog_images.json: model_title for {model_key!r} is "
                f"{model_title!r}, expected {model.title!r}"
            )

        source_file = _require_str(raw_entry, "source_file", model_key=model_key)
        if Path(source_file).name != source_file or source_file in {".", ".."}:
            raise AssetValidationError(
                f"catalog_images.json: source_file for {model_key!r} must be "
                f"a plain filename, got {source_file!r}"
            )
        source_path_value = _require_str(
            raw_entry, "source_path", model_key=model_key
        )
        if source_path_value != f"assets/{source_file}":
            raise AssetValidationError(
                f"catalog_images.json: source_path for {model_key!r} is "
                f"{source_path_value!r}, expected {'assets/' + source_file!r}"
            )

        mime_type = _require_str(raw_entry, "mime_type", model_key=model_key)
        if mime_type != "image/webp":
            raise AssetValidationError(
                f"catalog_images.json: unsupported mime_type {mime_type!r} "
                f"for {model_key!r}"
            )
        if raw_entry.get("is_primary") is not True:
            raise AssetValidationError(
                f"catalog_images.json: initial image for {model_key!r} "
                "must be primary"
            )
        if raw_entry.get("sort_order") != 0:
            raise AssetValidationError(
                f"catalog_images.json: initial image for {model_key!r} "
                "must have sort_order 0"
            )
        if raw_entry.get("catalog_role") != "primary":
            raise AssetValidationError(
                f"catalog_images.json: initial image for {model_key!r} "
                "must have catalog_role 'primary'"
            )

        expected_units = units_per_model.get(model_key, 0)
        physical_units_count = _require_int(
            raw_entry, "physical_units_count", model_key=model_key
        )
        if physical_units_count != expected_units:
            raise AssetValidationError(
                f"catalog_images.json: physical_units_count for {model_key!r} "
                f"is {physical_units_count}, expected {expected_units}"
            )

        manifest_width = _require_int(raw_entry, "width", model_key=model_key)
        manifest_height = _require_int(raw_entry, "height", model_key=model_key)
        manifest_sha256 = _require_str(raw_entry, "sha256", model_key=model_key)
        if len(manifest_sha256) != 64:
            raise AssetValidationError(
                f"catalog_images.json: invalid sha256 for {model_key!r}"
            )

        source_path = root / "assets" / source_file
        if not source_path.is_file():
            raise AssetValidationError(
                f"Catalog image not found for {model_key!r}: {source_path}"
            )
        try:
            data = source_path.read_bytes()
        except OSError as exc:
            raise AssetValidationError(
                f"Cannot read catalog image {source_path}: {exc}"
            ) from exc

        actual_sha256 = hashlib.sha256(data).hexdigest()
        if actual_sha256 != manifest_sha256:
            raise AssetValidationError(
                f"SHA-256 mismatch for {source_path}: expected "
                f"{manifest_sha256}, got {actual_sha256}"
            )

        width, height = _read_webp_dimensions(data, source_name=str(source_path))
        if (width, height) != (manifest_width, manifest_height):
            raise AssetValidationError(
                f"Dimension mismatch for {source_path}: manifest says "
                f"{manifest_width}x{manifest_height}, WebP is {width}x{height}"
            )

        assets[model_key] = CatalogImageAsset(
            model_key=model_key,
            original_filename=source_file,
            source_path=source_path,
            mime_type=mime_type,
            width=width,
            height=height,
            sha256=actual_sha256,
            physical_units_count=physical_units_count,
        )

    missing_keys = sorted(set(models_by_key) - set(assets))
    if missing_keys:
        raise AssetValidationError(
            "catalog_images.json: missing images for models: "
            + ", ".join(missing_keys)
        )
    return assets
