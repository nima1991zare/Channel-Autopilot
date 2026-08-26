"""Read-only Telethon userbot for scraping PUBLIC Telegram channels.

Isolation rules (important):
  * Completely optional — controlled by TELETHON_API_ID / TELETHON_API_HASH.
  * Runs on its own client & session file; any failure here is caught by the
    fetch job and can never crash the aiogram bot.
  * Login is interactive and done ONCE via `python telethon_login.py`
    (see README). If the session is missing/unauthorised, telegram sources
    are skipped with a warning instead of raising.
  * Use a spare/secondary Telegram account for this session.
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from loguru import logger

from bot.config import get_settings
from bot.services.ingest.base import RawItem

try:  # telethon is in requirements, but keep the bot importable without it
    from telethon import TelegramClient
    from telethon.errors import RPCError
    from telethon.tl.types import Message, MessageMediaDocument, MessageMediaPhoto

    TELETHON_AVAILABLE = True
except ImportError:  # pragma: no cover
    TELETHON_AVAILABLE = False


class TelethonScraper:
    """Lazy, self-healing wrapper around a read-only Telethon client."""

    def __init__(self) -> None:
        self._client: Any = None
        self._lock = asyncio.Lock()
        self._warned = False

    async def _get_client(self) -> Any:
        settings = get_settings()
        if not (TELETHON_AVAILABLE and settings.telethon_enabled):
            return None
        async with self._lock:
            if self._client is not None and self._client.is_connected():
                return self._client
            session_path = Path("data") / settings.telethon_session_name
            session_path.parent.mkdir(parents=True, exist_ok=True)
            client = TelegramClient(
                str(session_path), settings.telethon_api_id, settings.telethon_api_hash
            )
            await client.connect()
            if not await client.is_user_authorized():
                if not self._warned:
                    logger.warning(
                        "Telethon session not authorised — run `python telethon_login.py` "
                        "once to log in. Telegram sources are skipped until then."
                    )
                    self._warned = True
                await client.disconnect()
                return None
            self._client = client
            logger.info("Telethon scraper connected (session={})", settings.telethon_session_name)
            return client

    async def fetch(self, handle: str, min_id: int = 0, limit: int = 20) -> list[RawItem]:
        """Fetch messages newer than `min_id` from a public channel."""
        client = await self._get_client()
        if client is None:
            return []

        settings = get_settings()
        media_dir = Path(settings.media_dir)
        media_dir.mkdir(parents=True, exist_ok=True)
        max_bytes = settings.max_media_mb * 1024 * 1024

        handle = handle.strip().removeprefix("https://t.me/").removeprefix("t.me/")
        handle = handle.lstrip("@")

        try:
            entity = await client.get_entity(handle)
            messages: list[Message] = await client.get_messages(
                entity, limit=limit if min_id else 5, min_id=min_id
            )
        except RPCError as exc:
            raise RuntimeError(f"Telethon RPC error for @{handle}: {exc}") from exc

        items: list[RawItem] = []
        for msg in reversed(messages):  # oldest first
            text = (msg.text or "").strip()
            media = await self._extract_media(client, msg, media_dir, max_bytes)
            if not text and not media:
                continue
            items.append(
                RawItem(
                    text=text or "(media post)",
                    url=f"https://t.me/{handle}/{msg.id}",
                    media=media,
                    external_id=str(msg.id),
                    published_at=msg.date.replace(tzinfo=None) if msg.date else None,
                    extra={"tg_msg_id": msg.id},
                )
            )
        return items

    @staticmethod
    async def _extract_media(
        client: Any, msg: "Message", media_dir: Path, max_bytes: int
    ) -> dict[str, Any] | None:
        try:
            if isinstance(msg.media, MessageMediaPhoto):
                path = await client.download_media(msg, file=str(media_dir))
                return {"photos": [str(path)], "video": None} if path else None
            if isinstance(msg.media, MessageMediaDocument) and msg.video:
                size = getattr(msg.document, "size", 0) or 0
                if 0 < size <= max_bytes:
                    path = await client.download_media(msg, file=str(media_dir))
                    return {"photos": [], "video": str(path)} if path else None
                logger.debug("Skipping large video ({} bytes) in msg {}", size, msg.id)
        except Exception as exc:  # noqa: BLE001 — media failure must not kill the post
            logger.warning("Media download failed for msg {}: {}", msg.id, exc)
        return None

    async def close(self) -> None:
        if self._client is not None:
            await self._client.disconnect()
            self._client = None


_scraper: TelethonScraper | None = None


def get_scraper() -> TelethonScraper:
    global _scraper
    if _scraper is None:
        _scraper = TelethonScraper()
    return _scraper
