"""Small shared helpers: text normalisation, time windows, hashing."""

from __future__ import annotations

import hashlib
import re
from datetime import datetime, time

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_URL_RE = re.compile(r"https?://\S+")


def strip_html(text: str) -> str:
    """Remove HTML tags and unescape basic entities."""
    import html as _html

    return _html.unescape(_TAG_RE.sub(" ", text or ""))


def normalize_text(text: str) -> str:
    """Normalise text for hashing / similarity: lowercase, no urls, single spaces."""
    text = strip_html(text).lower()
    text = _URL_RE.sub("", text)
    text = re.sub(r"[^\w\s\u0600-\u06FF]", " ", text)  # keep word chars + Arabic block
    return _WS_RE.sub(" ", text).strip()


def content_hash(text: str, url: str | None) -> str:
    """Exact dedup key: SHA-256 of normalized text + source URL."""
    basis = normalize_text(text) + "|" + (url or "")
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()


def parse_hhmm(value: str) -> time | None:
    try:
        h, m = value.strip().split(":")
        return time(int(h), int(m))
    except (ValueError, AttributeError):
        return None


def in_quiet_hours(now: datetime, quiet: str | None) -> bool:
    """quiet is 'HH:MM-HH:MM'; supports ranges that span midnight."""
    if not quiet:
        return False
    try:
        start_s, end_s = quiet.split("-")
    except ValueError:
        return False
    start, end = parse_hhmm(start_s), parse_hhmm(end_s)
    if start is None or end is None:
        return False
    t = now.time()
    if start <= end:
        return start <= t < end
    return t >= start or t < end  # overnight range, e.g. 23:00-07:00


def truncate(text: str, limit: int, ellipsis: str = "…") -> str:
    if len(text) <= limit:
        return text
    cut = text[: limit - len(ellipsis)]
    # prefer to cut on a word boundary
    space = cut.rfind(" ")
    if space > limit * 0.6:
        cut = cut[:space]
    return cut.rstrip() + ellipsis
