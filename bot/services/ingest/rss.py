"""RSS / Atom feed fetcher (httpx + feedparser).

feedparser.parse is CPU-bound/blocking → executed in a thread.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

import feedparser
from loguru import logger

from bot.services.ingest.base import RawItem, make_http_client
from bot.utils import strip_html

MAX_ENTRIES = 25


def _entry_media(entry: Any) -> dict[str, Any] | None:
    photos: list[str] = []
    for key in ("media_content", "media_thumbnail"):
        for m in getattr(entry, key, None) or []:
            u = m.get("url")
            if u and m.get("medium", "image") in ("image", None, ""):
                photos.append(u)
    for enc in getattr(entry, "enclosures", None) or []:
        if str(enc.get("type", "")).startswith("image/") and enc.get("href"):
            photos.append(enc["href"])
    if photos:
        return {"photos": photos[:1], "video": None}
    return None


def _entry_date(entry: Any) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        parsed = getattr(entry, key, None)
        if parsed:
            try:
                return datetime(*parsed[:6])
            except (TypeError, ValueError):
                continue
    return None


def _parse_feed(content: bytes) -> Any:
    return feedparser.parse(content)


async def fetch_rss(url: str, limit: int = MAX_ENTRIES) -> list[RawItem]:
    """Fetch and parse a feed, newest entries first."""
    async with make_http_client() as client:
        resp = await client.get(url)
        resp.raise_for_status()

    parsed = await asyncio.to_thread(_parse_feed, resp.content)
    if parsed.bozo and not parsed.entries:
        raise ValueError(f"Feed unparsable: {parsed.bozo_exception}")

    items: list[RawItem] = []
    for entry in parsed.entries[:limit]:
        title = strip_html(getattr(entry, "title", "") or "").strip()
        summary = strip_html(getattr(entry, "summary", "") or "").strip()
        if summary.lower().startswith(title.lower()):
            text = summary
        else:
            text = f"{title}\n\n{summary}".strip()
        if not text:
            continue
        items.append(
            RawItem(
                text=text,
                url=getattr(entry, "link", None),
                media=_entry_media(entry),
                external_id=getattr(entry, "id", None) or getattr(entry, "link", None),
                published_at=_entry_date(entry),
                extra={"feed_title": parsed.feed.get("title", "")},
            )
        )
    logger.debug("RSS {}: {} entries", url, len(items))
    return items
