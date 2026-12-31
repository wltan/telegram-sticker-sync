from __future__ import annotations

import argparse
import os
import sys

from .api import TelegramAPIError, TelegramClient
from .manifest import ManifestError, load_manifest
from .reconcile import inspect_existing, plan_reconciliation


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Synchronize Git-managed Telegram sticker sets")
    parser.add_argument("manifest", help="Path to manifest.yaml")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="Apply changes instead of printing a plan")
    mode.add_argument("--dry-run", action="store_true", help="Print the plan without applying changes")
    parser.add_argument("--bot-token", default=os.getenv("TELEGRAM_BOT_TOKEN"))
    parser.add_argument(
        "--channel",
        default=os.getenv("TELEGRAM_STICKER_CHANNEL"),
        help="Optional channel username or numeric chat ID to announce a new sticker set",
    )
    parser.add_argument("--api-base-url", default=os.getenv("TELEGRAM_API_BASE_URL", "https://api.telegram.org"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        channel: str | int | None = args.channel
        if channel and channel.lstrip("-").isdigit():
            channel = int(channel)
        client = TelegramClient(args.bot_token or "", args.api_base_url)
        actual_bot_username = client.get_bot_username()
        manifest = load_manifest(args.manifest, actual_bot_username, channel)
        existing, hashes = inspect_existing(client, manifest)
        actions, has_changes = plan_reconciliation(manifest, existing, hashes)

        if not has_changes:
            print("No changes.")
            return 0

        for action in actions:
            print(f"{action.action}: {action.details}")

        if not args.apply:
            print("Dry run. Use --apply to make changes.")
            return 0
        from .apply import apply_plan

        apply_plan(client, manifest, existing, actions)
        print("Applied.")
        return 0
    except (ManifestError, TelegramAPIError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

