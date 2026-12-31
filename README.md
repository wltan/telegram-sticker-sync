# telegram-sticker-sync

Asset-independent reconciler for Git-managed Telegram sticker sets.

The caller repository owns a manifest and sticker assets. The framework validates the desired state and reconciles it through the Telegram Bot API.

## Manifest

```yaml
owner_user_id: 123456789
name: company_reactions
channel: "@my_sticker_channel"
title: Company Reactions
type: regular
needs_repainting: false

stickers:
  - id: wave
    file: assets/wave.webp
    format: static
    emojis: ["👋", "😀"]
    keywords: ["hello", "wave"]
```

Rules:

- The bot username is fetched from the Telegram token automatically through `getMe`.
- `name` is the pack name without the suffix; `_by_<bot_username>` is added automatically.
- Existing fully suffixed names are normalized using the token's actual bot username.
- `channel` is optional. Use `@channel_username` or a numeric chat ID to announce newly created sets.
- Regular sets start with 1-50 stickers and may contain up to 120.
- Custom emoji sets may contain up to 200.
- Static sticker files must be PNG or WEBP.
- Animated sticker files must be TGS.
- Video sticker files must be WEBM.
- Every sticker needs 1-20 emojis.
- All keywords are optional and limited to 20 entries totaling at most 64 characters.

## Local usage

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e .
$env:TELEGRAM_BOT_TOKEN="..."
.venv\Scripts\telegram-sticker-sync manifest.yaml
.venv\Scripts\telegram-sticker-sync manifest.yaml --apply
telegram-sticker-sync manifest.yaml --apply --channel "@my_sticker_channel"
```

## Reusable GitHub workflow

In an asset repository:

```yaml
jobs:
  sync:
    uses: your-org/telegram-sticker-sync/.github/workflows/sync.yml@main
    with:
      manifest: manifest.yaml
      channel: "@my_sticker_channel"
      dry_run: false
    secrets:
      TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
```

Production callers should test a change on `dry_run: true` before applying it.
