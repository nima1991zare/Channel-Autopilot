"""Deterministic preparation of ingested content for Telegram."""

from __future__ import annotations

from bot.services.publish.formatting import format_post


def prepare_post(text: str, url: str | None, source_title: str | None) -> str:
    """Preserve source text and add a linked attribution when available."""
    return format_post(
        text=text,
        url=url,
        source_title=source_title,
    )
