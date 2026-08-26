"""Shared ingestion primitives."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import httpx

USER_AGENT = "Mozilla/5.0 (compatible; TelegramChannelRelay/1.0; +https://example.invalid)"

HTTP_TIMEOUT = httpx.Timeout(20.0, connect=10.0)


@dataclass(slots=True)
class RawItem:
    """A source-agnostic piece of content produced by a fetcher."""

    text: str
    url: str | None = None
    media: dict[str, Any] | None = None  # {"photos": [...], "video": ...}
    external_id: str | None = None
    published_at: datetime | None = None
    extra: dict[str, Any] = field(default_factory=dict)


def matches_filters(text: str, filters: dict[str, Any] | None) -> bool:
    """Keyword include/exclude filters, case-insensitive substring match.

    - include: if non-empty, at least one keyword must be present
    - exclude: no keyword may be present
    """
    if not filters:
        return True
    haystack = (text or "").lower()
    include = [k.lower() for k in filters.get("include") or [] if k.strip()]
    exclude = [k.lower() for k in filters.get("exclude") or [] if k.strip()]
    if include and not any(k in haystack for k in include):
        return False
    if exclude and any(k in haystack for k in exclude):
        return False
    return True


def make_http_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        timeout=HTTP_TIMEOUT,
        follow_redirects=True,
    )
