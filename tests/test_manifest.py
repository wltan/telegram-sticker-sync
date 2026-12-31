import tempfile
import unittest
from pathlib import Path

from telegram_sticker_sync.manifest import ManifestError, load_manifest


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "assets").mkdir()
        (self.root / "assets" / "wave.webp").write_bytes(b"fake-webp")

    def tearDown(self):
        self.temp.cleanup()

    def write_manifest(self, text: str) -> Path:
        path = self.root / "manifest.yaml"
        path.write_text(text, encoding="utf-8")
        return path

    def test_load_valid_manifest(self):
        path = self.write_manifest(
            """
owner_user_id: 123
name: test_stickers_by_test_bot
title: Test
stickers:
  - id: wave
    file: assets/wave.webp
    format: static
    emojis: ["wave", "hello"]
    keywords: ["hi"]
"""
        )
        manifest = load_manifest(path)
        self.assertEqual(manifest.name, "test_stickers_by_test_bot")
        self.assertEqual(manifest.stickers[0].sha256, manifest.stickers[0].sha256)
        self.assertEqual(manifest.stickers[0].emojis, ("wave", "hello"))

    def test_missing_asset_is_rejected(self):
        path = self.write_manifest(
            """
owner_user_id: 123
name: test_stickers_by_test_bot
title: Test
stickers:
  - id: missing
    file: assets/missing.webp
    format: static
    emojis: ["x"]
"""
        )
        with self.assertRaises(ManifestError):
            load_manifest(path)

    def test_invalid_name_is_rejected(self):
        path = self.write_manifest(
            """
owner_user_id: 123
name: invalid-name
title: Test
stickers:
  - id: wave
    file: assets/wave.webp
    format: static
    emojis: ["wave"]
"""
        )
        with self.assertRaises(ManifestError):
            load_manifest(path)

    def test_resolved_bot_username_is_appended_to_base_name(self):
        path = self.write_manifest(
            """
owner_user_id: 123
name: test_stickers
title: Test
stickers:
  - id: wave
    file: assets/wave.webp
    format: static
    emojis: ["wave"]
"""
        )
        manifest = load_manifest(path, "test_bot")
        self.assertEqual(manifest.name, "test_stickers_by_test_bot")
        self.assertEqual(manifest.bot_username, "test_bot")

    def test_resolved_username_replaces_existing_suffix(self):
        path = self.write_manifest(
            """
owner_user_id: 123
name: test_stickers_by_old_bot
title: Test
stickers:
  - id: wave
    file: assets/wave.webp
    format: static
    emojis: ["wave"]
"""
        )
        manifest = load_manifest(path, "new_bot")
        self.assertEqual(manifest.name, "test_stickers_by_new_bot")

    def test_fully_suffixed_name_is_normalized(self):
        path = self.write_manifest(
            """
owner_user_id: 123
name: test_stickers_by_old_bot
title: Test
stickers:
  - id: wave
    file: assets/wave.webp
    format: static
    emojis: ["wave"]
"""
        )
        manifest = load_manifest(path, "new_bot")
        self.assertEqual(manifest.name, "test_stickers_by_new_bot")

    def test_optional_channel_is_loaded(self):
        path = self.write_manifest(
            """
owner_user_id: 123
name: test_stickers
channel: "@sticker_channel"
title: Test
stickers:
  - id: wave
    file: assets/wave.webp
    format: static
    emojis: ["wave"]
"""
        )
        manifest = load_manifest(path, "test_bot")
        self.assertEqual(manifest.channel, "@sticker_channel")

    def test_channel_cli_override_is_loaded(self):
        path = self.write_manifest(
            """
owner_user_id: 123
name: test_stickers
channel: "@old_channel"
title: Test
stickers:
  - id: wave
    file: assets/wave.webp
    format: static
    emojis: ["wave"]
"""
        )
        manifest = load_manifest(path, "test_bot", "@new_channel")
        self.assertEqual(manifest.channel, "@new_channel")

    def test_fully_suffixed_name_derives_bot_username(self):
        path = self.write_manifest(
            """
owner_user_id: 123
name: test_stickers_by_test_bot
title: Test
stickers:
  - id: wave
    file: assets/wave.webp
    format: static
    emojis: ["wave"]
"""
        )
        manifest = load_manifest(path)
        self.assertEqual(manifest.bot_username, "test_bot")


if __name__ == "__main__":
    unittest.main()
