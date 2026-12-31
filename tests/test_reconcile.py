from hashlib import sha256
import tempfile
import unittest
from pathlib import Path

from telegram_sticker_sync.manifest import load_manifest
from telegram_sticker_sync.reconcile import plan_reconciliation


class ReconcileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "assets").mkdir()
        (self.root / "assets" / "wave.webp").write_bytes(b"wave")
        (self.root / "manifest.yaml").write_text(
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
        self.manifest = load_manifest(self.root / "manifest.yaml")

    def tearDown(self):
        self.temp.cleanup()

    def test_create_plan_for_missing_set(self):
        actions, has_changes = plan_reconciliation(self.manifest, None)
        self.assertTrue(has_changes)
        self.assertEqual(actions[0].action, "create")

    def test_unchanged_set_has_no_changes(self):
        digest = sha256(b"wave").hexdigest()
        existing = {
            "title": "Test",
            "stickers": [
                {"file_id": "file-1", "emoji_list": ["wave"]}
            ],
        }
        actions, has_changes = plan_reconciliation(
            self.manifest,
            existing,
            {"file-1": digest},
        )
        self.assertFalse(has_changes)
        self.assertEqual(actions, [])

    def test_title_change_is_planned(self):
        existing = {"title": "Old", "stickers": []}
        actions, has_changes = plan_reconciliation(self.manifest, existing, {})
        self.assertTrue(has_changes)
        self.assertEqual(actions[0].action, "title")


if __name__ == "__main__":
    unittest.main()
