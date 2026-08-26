"""Ingestion job: poll due sources and store new items (exact dedup here).

Idempotency: the tick runs with max_instances=1 and every insert is protected
by the unique content_hash constraint, so overlapping or repeated runs can
never create duplicate items.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta

from aiogram import Bot
from loguru import logger
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from bot.db import session_scope
from bot.models import Channel, Item, ItemStatus, Source, SourceType
from bot.models.base import utcnow
from bot.notify import failure_tracker
from bot.services.ingest import (
    RawItem,
    fetch_rss,
    fetch_youtube,
    get_scraper,
    matches_filters,
)

CONCURRENT_FETCHES = 4


async def fetch_source_items(source: Source) -> list[RawItem]:
    """Dispatch to the right fetcher. Also used by the admin 'test fetch'."""
    if source.type == SourceType.RSS:
        return await fetch_rss(source.url_or_handle)
    if source.type == SourceType.YOUTUBE:
        return await fetch_youtube(source.url_or_handle)
    if source.type == SourceType.TELEGRAM:
        min_id = int(source.cursor or 0)
        return await get_scraper().fetch(source.url_or_handle, min_id=min_id)
    raise ValueError(f"Unknown source type: {source.type}")


async def _store_items(source_id: int, channel_id: int, raw_items: list[RawItem]) -> int:
    """Insert raw items as NEW; unique hash constraint drops exact duplicates."""
    from bot.utils import content_hash

    stored = 0
    for raw in raw_items:
        if not raw.text.strip():
            continue
        chash = content_hash(raw.text, raw.url)
        async with session_scope() as session:
            exists = await session.scalar(select(Item.id).where(Item.content_hash == chash))
            if exists:
                continue
            session.add(
                Item(
                    source_id=source_id,
                    channel_id=channel_id,
                    orig_text=raw.text[:16000],
                    orig_media=raw.media,
                    url=raw.url,
                    content_hash=chash,
                    status=ItemStatus.NEW,
                )
            )
            try:
                await session.flush()
                stored += 1
            except IntegrityError:  # racing insert — exact duplicate
                await session.rollback()
    return stored


async def _fetch_one(bot: Bot, source_id: int) -> None:
    async with session_scope() as session:
        source = await session.get(Source, source_id)
        if source is None or not source.enabled:
            return
        channel_id = source.channel_id
        filters = source.filters
        job_key = f"fetch:{source.type}:{source_id}"

    try:
        raw_items = await fetch_source_items(source)
    except Exception as exc:  # noqa: BLE001 — one bad source must not stop the rest
        async with session_scope() as session:
            src = await session.get(Source, source_id)
            if src:
                src.last_fetched_at = utcnow()
                src.last_error = str(exc)[:500]
        await failure_tracker.failed(job_key, bot, str(exc))
        return

    failure_tracker.ok(job_key)
    kept = [r for r in raw_items if matches_filters(r.text, filters)]
    stored = await _store_items(source_id, channel_id, kept)

    async with session_scope() as session:
        src = await session.get(Source, source_id)
        if src is None:
            return
        src.last_fetched_at = utcnow()
        src.last_error = None
        if src.type == SourceType.TELEGRAM and raw_items:
            max_id = max(int(r.extra.get("tg_msg_id", 0)) for r in raw_items)
            src.cursor = str(max(max_id, int(src.cursor or 0)))
        if not src.title and raw_items and raw_items[0].extra.get("feed_title"):
            src.title = str(raw_items[0].extra["feed_title"])[:255]

    if stored:
        logger.info(
            "Source {} ({}): +{} new items ({} fetched, {} filtered out)",
            source_id, source.url_or_handle[:40], stored, len(raw_items), len(raw_items) - len(kept),
        )


async def fetch_tick(bot: Bot) -> None:
    """Find sources whose interval elapsed and fetch them concurrently."""
    now = utcnow()
    async with session_scope() as session:
        rows = (
            await session.execute(
                select(Source.id, Source.interval_minutes, Source.last_fetched_at)
                .join(Channel, Source.channel_id == Channel.id)
                .where(Source.enabled.is_(True), Channel.enabled.is_(True))
            )
        ).all()

    due = [
        sid
        for sid, interval, last in rows
        if last is None or now - last >= timedelta(minutes=max(1, interval))
    ]
    if not due:
        return

    sem = asyncio.Semaphore(CONCURRENT_FETCHES)

    async def guarded(sid: int) -> None:
        async with sem:
            await _fetch_one(bot, sid)

    await asyncio.gather(*(guarded(sid) for sid in due))
