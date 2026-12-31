import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from telegram_sticker_sync.apply import apply_create
from telegram_sticker_sync.api import TelegramClient
from telegram_sticker_sync.manifest import load_manifest


class FakeClient:
    def __init__(self):
        self.calls = []

    def upload_sticker_file(self, user_id, sticker_format, path):
        self.calls.append(("upload", user_id, sticker_format, path.name))
        return f"file-{path.name}"

    def call(self, method, data):
        self.calls.append((method, data))
        return True


class ApplyTests(unittest.TestCase):
    def test_bot_username_is_read_from_get_me(self):
        client = TelegramClient("test-token")
        with patch.object(client, "call", return_value={"username": "MyBot"}):
            self.assertEqual(client.get_bot_username(), "MyBot")

    def test_create_uploads_assets_and_calls_create_method(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "assets").mkdir()
            (root / "assets" / "wave.webp").write_bytes(b"wave")
            (root / "manifest.yaml").write_text(
                """
owner_user_id: 123
name: test_stickers_by_test_bot
title: Test
stickers:
  - id: wave
    file: assets/wave.webp
    format: static
    emojis: ["wave"]
""",
                encoding="utf-8",
            )
            manifest = load_manifest(root / "manifest.yaml", "test_bot")
            client = FakeClient()
            apply_create(client, manifest)

        methods = [call[0] for call in client.calls]
        self.assertIn("upload", methods)
        self.assertIn("createNewStickerSet", methods)
        create = next(call for call in client.calls if call[0] == "createNewStickerSet")
        self.assertEqual(create[1]["name"], "test_stickers_by_test_bot")
        self.assertEqual(create[1]["stickers"][0]["sticker"], "file-wave.webp")

    def test_create_posts_install_link_to_channel(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "assets").mkdir()
            (root / "assets" / "wave.webp").write_bytes(b"wave")
            (root / "manifest.yaml").write_text(
                """
owner_user_id: 123
name: test_stickers
channel: "@sticker_channel"
title: Test Stickers
stickers:
  - id: wave
    file: assets/wave.webp
    format: static
    emojis: ["wave"]
""",
                encoding="utf-8",
            )
            manifest = load_manifest(root / "manifest.yaml", "test_bot")
            client = FakeClient()
            apply_create(client, manifest)

        send = next(call for call in client.calls if call[0] == "sendMessage")
        self.assertEqual(send[1]["chat_id"], "@sticker_channel")
        self.assertEqual(
            send[1]["text"],
            "Test Stickers\nhttps://t.me/addstickers/test_stickers_by_test_bot",
        )


if __name__ == "__main__":
    unittest.main()
