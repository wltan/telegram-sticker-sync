from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any


class TelegramAPIError(RuntimeError):
    pass


class TelegramClient:
    def __init__(self, token: str, base_url: str = "https://api.telegram.org"):
        if not token:
            raise TelegramAPIError("Telegram bot token is empty")
        self.token = token
        self.base_url = base_url.rstrip("/")

    def call(self, method: str, data: dict[str, Any] | None = None) -> Any:
        url = f"{self.base_url}/bot{self.token}/{method}"
        payload = data or {}
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                result = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise TelegramAPIError(f"{method} failed: {exc}") from exc

        if not result.get("ok"):
            description = result.get("description", "unknown Telegram API error")
            raise TelegramAPIError(f"{method} failed: {description}")
        return result["result"]

    def get_bot_username(self) -> str:
        result = self.call("getMe")
        username = result.get("username")
        if not isinstance(username, str) or not username:
            raise TelegramAPIError("getMe returned no bot username")
        return username

    def upload_file(self, method: str, field: str, path: Path, fields: dict[str, str]) -> Any:
        boundary = "----telegramstickersync"
        chunks: list[bytes] = []

        for key, value in fields.items():
            chunks.extend([
                f"--{boundary}\r\n".encode(),
                f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode(),
                str(value).encode(),
                b"\r\n",
            ])

        chunks.extend([
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="{field}"; filename="{path.name}"\r\n'.encode(),
            b"Content-Type: application/octet-stream\r\n\r\n",
            path.read_bytes(),
            b"\r\n",
            f"--{boundary}--\r\n".encode(),
        ])

        body = b"".join(chunks)
        url = f"{self.base_url}/bot{self.token}/{method}"
        request = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                result = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            raise TelegramAPIError(f"{method} failed: {exc}") from exc

        if not result.get("ok"):
            raise TelegramAPIError(f"{method} failed: {result.get('description', 'unknown error')}")
        return result["result"]

    def download_file(self, file_id: str) -> bytes:
        file_info = self.call("getFile", {"file_id": file_id})
        file_path = file_info.get("file_path")
        if not file_path:
            raise TelegramAPIError("getFile returned no file_path")
        url = f"{self.base_url}/file/bot{self.token}/{urllib.parse.quote(file_path)}"
        try:
            with urllib.request.urlopen(url, timeout=120) as response:
                return response.read()
        except Exception as exc:
            raise TelegramAPIError(f"download file {file_id} failed: {exc}") from exc

    def upload_sticker_file(
        self,
        user_id: int,
        sticker_format: str,
        path: Path,
    ) -> str:
        result = self.upload_file(
            "uploadStickerFile",
            "sticker",
            path,
            {
                "user_id": str(user_id),
                "sticker_format": sticker_format,
            },
        )
        return result["file_id"]

