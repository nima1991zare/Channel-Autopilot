"""YouTube channel ingestion via public RSS feeds — no API key required.

Accepted `url_or_handle` values:
  - channel id:            UCxxxxxxxxxxxxxxxxxxxxxx
  - full channel URL:      https://www.youtube.com/channel/UC...
  - handle URL / handle:   https://www.youtube.com/@vsauce  or  @vsauce
  - a ready feed URL:      https://www.youtube.com/feeds/videos.xml?channel_id=UC...

For handles the channel id is resolved once by scraping the channel page
(`"channelId":"UC..."`), then the standard RSS feed is used.
"""

from __future__ import annotations

import re

from loguru import logger

from bot.services.ingest.base import RawItem, make_http_client
from bot.services.ingest.rss import fetch_rss

FEED_TPL = "https://www.youtube.com/feeds/videos.xml?channel_id={cid}"
_CID_RE = re.compile(r"\"channelId\":\"(UC[0-9A-Za-z_-]{22})\"")
_UC_RE = re.compile(r"(UC[0-9A-Za-z_-]{22})")

# tiny in-process cache: handle -> channel_id
_resolved: dict[str, str] = {}


async def resolve_feed_url(url_or_handle: str) -> str:
    raw = url_or_handle.strip()
    if "feeds/videos.xml" in raw:
        return raw
    m = _UC_RE.search(raw)
    if m:
        return FEED_TPL.format(cid=m.group(1))

    # a handle: "@name" or a URL containing "@name"
    handle = raw
    if "youtube.com" in raw:
        part = raw.split("youtube.com/", 1)[-1]
        handle = part.split("/")[0].split("?")[0]
    if not handle.startswith("@"):
        handle = "@" + handle.lstrip("/")

    if handle in _resolved:
        return FEED_TPL.format(cid=_resolved[handle])

    page_url = f"https://www.youtube.com/{handle}"
    async with make_http_client() as client:
        resp = await client.get(page_url)
        resp.raise_for_status()
    m = _CID_RE.search(resp.text)
    if not m:
        raise ValueError(f"Could not resolve YouTube channel id for {url_or_handle!r}")
    _resolved[handle] = m.group(1)
    logger.info("Resolved YouTube {} -> {}", handle, m.group(1))
    return FEED_TPL.format(cid=m.group(1))


async def fetch_youtube(url_or_handle: str, limit: int = 10) -> list[RawItem]:
    """Videos as items: title + description; thumbnail as photo; link kept."""
    feed_url = await resolve_feed_url(url_or_handle)
    items = await fetch_rss(feed_url, limit=limit)
    for item in items:
        item.extra["is_youtube"] = True
        # YouTube RSS puts the thumbnail in media_thumbnail — already handled by
        # the RSS media extractor. Ensure the video link survives prominently.
        if item.url and item.url not in item.text:
            item.text = f"{item.text}\n\n{item.url}"
    return items
