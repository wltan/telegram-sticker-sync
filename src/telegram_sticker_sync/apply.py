from __future__ import annotations

from hashlib import sha256
from typing import Any

from .api import TelegramClient
from .manifest import StickerManifest, StickerAsset
from .reconcile import PlanAction


def _input_sticker(asset: StickerAsset) -> dict[str, Any]:
    value: dict[str, Any] = {
        "sticker": f"attach://{asset.id}",
        "format": asset.format,
        "emoji_list": list(asset.emojis),
    }
    if asset.keywords:
        value["keywords"] = list(asset.keywords)
    return value


def _uploaded_sticker(client: TelegramClient, manifest: StickerManifest, asset: StickerAsset) -> dict[str, Any]:
    file_id = client.upload_sticker_file(manifest.owner_user_id, asset.format, asset.file)
    sticker = _input_sticker(asset)
    sticker["sticker"] = file_id
    return sticker


def apply_create(client: TelegramClient, manifest: StickerManifest) -> None:
    stickers = [_uploaded_sticker(client, manifest, asset) for asset in manifest.stickers[:50]]
    client.call(
        "createNewStickerSet",
        {
            "user_id": manifest.owner_user_id,
            "name": manifest.name,
            "title": manifest.title,
            "stickers": stickers,
            "sticker_type": manifest.type,
            "needs_repainting": manifest.needs_repainting,
        },
    )
    for asset in manifest.stickers[50:]:
        sticker = _uploaded_sticker(client, manifest, asset)
        client.call(
            "addStickerToSet",
            {
                "user_id": manifest.owner_user_id,
                "name": manifest.name,
                "sticker": sticker,
            },
        )
    if manifest.channel is not None:
        client.call(
            "sendMessage",
            {
                "chat_id": manifest.channel,
                "text": f"{manifest.title}\nhttps://t.me/addstickers/{manifest.name}",
            },
        )


def apply_plan(
    client: TelegramClient,
    manifest: StickerManifest,
    existing: dict | None,
    actions: list[PlanAction],
) -> None:
    if existing is None:
        apply_create(client, manifest)
        return

    assets_by_id = {asset.id: asset for asset in manifest.stickers}
    for action in actions:
        if action.action == "title":
            client.call("setStickerSetTitle", {"name": manifest.name, "title": manifest.title})
        elif action.action == "emoji":
            asset = assets_by_id[action.sticker_id]
            existing_sticker = existing["stickers"][action.position]
            client.call(
                "setStickerEmojiList",
                {
                    "sticker": existing_sticker["file_id"],
                    "emoji_list": list(asset.emojis),
                },
            )
        elif action.action in {"replace", "add"}:
            asset = assets_by_id[action.sticker_id]
            sticker = _uploaded_sticker(client, manifest, asset)
            if action.action == "replace":
                existing_sticker = existing["stickers"][action.position]
                client.call(
                    "replaceStickerInSet",
                    {
                        "user_id": manifest.owner_user_id,
                        "name": manifest.name,
                        "old_sticker": existing_sticker["file_id"],
                        "sticker": sticker,
                    },
                )
            else:
                client.call(
                    "addStickerToSet",
                    {
                        "user_id": manifest.owner_user_id,
                        "name": manifest.name,
                        "sticker": sticker,
                    },
                )
        elif action.action == "delete":
            existing_sticker = existing["stickers"][action.position]
            client.call("deleteStickerFromSet", {"sticker": existing_sticker["file_id"]})
        elif action.action == "move":
            refreshed = client.call("getStickerSet", {"name": manifest.name})
            asset = assets_by_id[action.sticker_id]
            sticker = None
            for item in refreshed["stickers"]:
                if sha256(client.download_file(item["file_id"])).hexdigest() == asset.sha256:
                    sticker = item
                    break
            if sticker is None:
                raise RuntimeError(f"could not identify sticker for move: {action.sticker_id}")
            client.call(
                "setStickerPositionInSet",
                {"sticker": sticker["file_id"], "position": action.position},
            )

