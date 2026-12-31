from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from typing import Literal

from .api import TelegramClient
from .manifest import StickerManifest


@dataclass(frozen=True)
class PlanAction:
    action: Literal["create", "add", "replace", "delete", "move", "title", "emoji", "keywords"]
    sticker_id: str | None = None
    position: int | None = None
    details: str = ""


def plan_reconciliation(
    manifest: StickerManifest,
    existing: dict | None,
    existing_hashes: dict[str, str] | None = None,
) -> tuple[list[PlanAction], bool]:
    actions: list[PlanAction] = []
    existing_hashes = existing_hashes or {}

    if existing is None:
        actions.append(PlanAction("create", details=f"Create {manifest.name}"))
        return actions, True

    if existing.get("title") != manifest.title:
        actions.append(PlanAction("title", details=f"{existing.get('title')} -> {manifest.title}"))

    assets_by_hash = {asset.sha256: asset for asset in manifest.stickers}
    for sticker in existing.get("stickers", []):
        digest = existing_hashes.get(sticker["file_id"])
        asset = assets_by_hash.get(digest)
        if asset is not None:
            if tuple(sticker.get("emoji_list", ()) ) != asset.emojis:
                actions.append(
                    PlanAction(
                        "emoji",
                        sticker_id=asset.id,
                        position=existing["stickers"].index(sticker),
                        details=f"Update emoji list for {asset.id}",
                    )
                )

    existing_stickers = existing.get("stickers", [])
    by_hash: dict[str, dict] = {}
    used_ids: set[str] = set()

    for index, sticker in enumerate(existing_stickers):
        file_id = sticker["file_id"]
        digest = existing_hashes.get(file_id)
        if digest:
            by_hash[digest] = sticker

    desired_by_hash = {asset.sha256: asset for asset in manifest.stickers}
    target_ids: list[str | None] = []

    for desired_asset in manifest.stickers:
        match = by_hash.get(desired_asset.sha256)
        if match is not None:
            target_ids.append(match["file_id"])
            used_ids.add(match["file_id"])
        else:
            target_ids.append(None)

    for index, existing_sticker in enumerate(existing_stickers):
        file_id = existing_sticker["file_id"]
        if file_id not in used_ids:
            desired_asset = manifest.stickers[index] if index < len(manifest.stickers) else None
            if desired_asset is not None:
                actions.append(
                    PlanAction(
                        "replace",
                        sticker_id=desired_asset.id,
                        position=index,
                        details=f"{desired_asset.id} at position {index}",
                    )
                )
            else:
                actions.append(
                    PlanAction(
                        "delete",
                        sticker_id=None,
                        position=index,
                        details=f"Remove existing sticker at position {index}",
                    )
                )

    existing_by_position = list(existing_stickers)
    for index, desired_asset in enumerate(manifest.stickers):
        file_id = target_ids[index]
        if file_id is None:
            continue
        old_index = next(
            (i for i, sticker in enumerate(existing_by_position) if sticker["file_id"] == file_id),
            None,
        )
        if old_index != index:
            actions.append(
                PlanAction(
                    "move",
                    sticker_id=desired_asset.id,
                    position=index,
                    details=f"Move {desired_asset.id} to position {index}",
                )
            )
            existing_by_position.insert(index, existing_by_position.pop(old_index))

    for index, desired_asset in enumerate(manifest.stickers):
        if target_ids[index] is None:
            if index < len(existing_stickers):
                if not any(a.action == "replace" and a.position == index for a in actions):
                    actions.append(
                        PlanAction(
                            "replace",
                            sticker_id=desired_asset.id,
                            position=index,
                            details=f"{desired_asset.id} at position {index}",
                        )
                    )
            else:
                actions.append(
                    PlanAction(
                        "add",
                        sticker_id=desired_asset.id,
                        position=index,
                        details=f"Add {desired_asset.id}",
                    )
                )

    return actions, bool(actions)


def inspect_existing(client: TelegramClient, manifest: StickerManifest) -> tuple[dict | None, dict[str, str]]:
    try:
        existing = client.call("getStickerSet", {"name": manifest.name})
    except Exception as exc:
        message = str(exc).lower()
        if "stickerset_invalid" in message or "not found" in message:
            return None, {}
        raise

    hashes: dict[str, str] = {}
    for sticker in existing.get("stickers", []):
        file_id = sticker["file_id"]
        hashes[file_id] = sha256(client.download_file(file_id)).hexdigest()
    return existing, hashes

