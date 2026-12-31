from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any

import yaml
import re


class ManifestError(ValueError):
    pass


@dataclass(frozen=True)
class StickerAsset:
    id: str
    file: Path
    format: str
    emojis: tuple[str, ...]
    keywords: tuple[str, ...]
    sha256: str


@dataclass(frozen=True)
class StickerManifest:
    owner_user_id: int
    name: str
    bot_username: str | None
    channel: str | int | None
    title: str
    type: str
    needs_repainting: bool
    stickers: tuple[StickerAsset, ...]
    root: Path


def _require(mapping: dict[str, Any], key: str, context: str) -> Any:
    if key not in mapping:
        raise ManifestError(f"{context}: missing required field '{key}'")
    return mapping[key]


def _validate_bot_username(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{4,31}", value):
        raise ManifestError(
            "bot_username must be 5-32 characters, begin with a letter, "
            "and contain only letters, digits, and underscores"
        )
    return value


def load_manifest(
    path: str | Path,
    resolved_bot_username: str | None = None,
    channel: str | int | None = None,
) -> StickerManifest:
    manifest_path = Path(path).resolve()
    if not manifest_path.is_file():
        raise ManifestError(f"manifest not found: {manifest_path}")

    try:
        data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ManifestError(f"invalid YAML: {exc}") from exc

    if not isinstance(data, dict):
        raise ManifestError("manifest root must be a mapping")

    owner_user_id = _require(data, "owner_user_id", "manifest")
    name = _require(data, "name", "manifest")
    effective_bot_username = resolved_bot_username
    effective_channel = channel if channel is not None else data.get("channel")
    title = _require(data, "title", "manifest")
    sticker_type = data.get("type", "regular")
    needs_repainting = data.get("needs_repainting", False)
    sticker_entries = _require(data, "stickers", "manifest")

    if not isinstance(owner_user_id, int):
        raise ManifestError("manifest.owner_user_id must be an integer")
    if not isinstance(name, str):
        raise ManifestError("manifest.name must be a string")
    if effective_bot_username is not None:
        if not isinstance(effective_bot_username, str):
            raise ManifestError("bot_username must be a string")
        effective_bot_username = _validate_bot_username(effective_bot_username)
        suffix_start = name.rfind("_by_")
        if suffix_start != -1:
            base_name = name[:suffix_start]
        else:
            base_name = name
        name = f"{base_name}_by_{effective_bot_username}"
    elif "_by_" in name:
        derived_username = name.rsplit("_by_", 1)[1]
        if derived_username:
            effective_bot_username = _validate_bot_username(derived_username)
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name):
        raise ManifestError(
            "manifest.name must contain only letters, digits, and underscores "
            "and begin with a letter"
        )
    if "__" in name:
        raise ManifestError("manifest.name cannot contain consecutive underscores")
    if not effective_bot_username and "_by_" not in name:
        raise ManifestError(
            "provide resolved_bot_username or use a manifest.name ending "
            "in '_by_<bot_username>'"
        )
    if len(name) > 64:
        raise ManifestError("manifest.name must be 1-64 characters")
    if not isinstance(title, str) or not 1 <= len(title) <= 64:
        raise ManifestError("manifest.title must be a string of 1-64 characters")
    if sticker_type not in {"regular", "mask", "custom_emoji"}:
        raise ManifestError("manifest.type must be regular, mask, or custom_emoji")
    if not isinstance(needs_repainting, bool):
        raise ManifestError("manifest.needs_repainting must be a boolean")
    if effective_channel is not None:
        if isinstance(effective_channel, bool) or not isinstance(effective_channel, (str, int)):
            raise ManifestError("channel must be a @channel_username or numeric chat ID")
        if isinstance(effective_channel, str) and effective_channel and not (
            effective_channel.startswith("@")
            or effective_channel.lstrip("-").isdigit()
        ):
            raise ManifestError("channel must be a @channel_username or numeric chat ID")
    if not isinstance(sticker_entries, list) or not sticker_entries:
        raise ManifestError("manifest.stickers must be a non-empty list")
    set_limit = 200 if sticker_type == "custom_emoji" else 120
    if len(sticker_entries) > set_limit:
        raise ManifestError("manifest.stickers exceeds the Telegram set limit")

    assets: list[StickerAsset] = []
    seen_ids: set[str] = set()
    base = manifest_path.parent

    for index, entry in enumerate(sticker_entries):
        context = f"manifest.stickers[{index}]"
        if not isinstance(entry, dict):
            raise ManifestError(f"{context} must be a mapping")
        sticker_id = _require(entry, "id", context)
        file_value = _require(entry, "file", context)
        sticker_format = _require(entry, "format", context)
        emojis = _require(entry, "emojis", context)
        keywords = entry.get("keywords", [])

        if not isinstance(sticker_id, str) or not sticker_id:
            raise ManifestError(f"{context}.id must be a non-empty string")
        if sticker_id in seen_ids:
            raise ManifestError(f"duplicate sticker id: {sticker_id}")
        seen_ids.add(sticker_id)
        if not isinstance(file_value, str):
            raise ManifestError(f"{context}.file must be a string")
        if sticker_format not in {"static", "animated", "video"}:
            raise ManifestError(f"{context}.format must be static, animated, or video")
        if not isinstance(emojis, list) or not 1 <= len(emojis) <= 20:
            raise ManifestError(f"{context}.emojis must contain 1-20 strings")
        if not all(isinstance(emoji, str) and emoji for emoji in emojis):
            raise ManifestError(f"{context}.emojis must contain only non-empty strings")
        if not isinstance(keywords, list) or not all(isinstance(word, str) for word in keywords):
            raise ManifestError(f"{context}.keywords must be a list of strings")
        if len(keywords) > 20 or sum(len(word) for word in keywords) > 64:
            raise ManifestError(f"{context}.keywords exceeds Telegram limits")

        asset_path = (base / file_value).resolve()
        if not asset_path.is_file():
            raise ManifestError(f"{context}.file not found: {asset_path}")
        suffix = asset_path.suffix.lower()
        expected_suffixes = {
            "static": {".png", ".webp"},
            "animated": {".tgs"},
            "video": {".webm"},
        }
        if suffix not in expected_suffixes[sticker_format]:
            raise ManifestError(
                f"{context}.file must use one of "
                f"{sorted(expected_suffixes[sticker_format])} for {sticker_format} stickers"
            )
        size_limits = {"static": 512 * 1024, "animated": 64 * 1024, "video": 256 * 1024}
        asset_size = asset_path.stat().st_size
        if asset_size == 0:
            raise ManifestError(f"{context}.file is empty")
        if asset_size > size_limits[sticker_format]:
            raise ManifestError(
                f"{context}.file exceeds the {size_limits[sticker_format]} byte limit"
            )

        assets.append(
            StickerAsset(
                id=sticker_id,
                file=asset_path,
                format=sticker_format,
                emojis=tuple(emojis),
                keywords=tuple(keywords),
                sha256=sha256(asset_path.read_bytes()).hexdigest(),
            )
        )

    return StickerManifest(
        owner_user_id=owner_user_id,
        name=name,
        bot_username=effective_bot_username,
        channel=effective_channel,
        title=title,
        type=sticker_type,
        needs_repainting=needs_repainting,
        stickers=tuple(assets),
        root=base,
    )

