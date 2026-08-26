"""Processing job: NEW items → fuzzy dedup → automation pipeline → QUEUED.

Idempotency: each item is claimed with an optimistic status transition
(UPDATE ... WHERE status='new'), so two overlapping runs can never process
the same item twice.
"""

from __future__ import annotations

from aiogram import Bot
from loguru import logger
from sqlalchemy import select, update

from bot.db import session_scope
from bot.models import Channel, Item, ItemStatus, Source
from bot.notify import failure_tracker
from bot.services.automation import get_ai_client, run_pipeline
from bot.services.dedup import encode_embedding, find_fuzzy_duplicate
from bot.utils import normalize_text

BATCH_SIZE = 6


async def _claim(session, item_id: int) -> bool:  # type: ignore[no-untyped-def]
    result = await session.execute(
        update(Item)
        .where(Item.id == item_id, Item.status == ItemStatus.NEW)
        .values(status=ItemStatus.PROCESSED)  # transient "in progress" marker
    )
    return bool(result.rowcount)


async def _process_one(item_id: int) -> None:
    automation = get_ai_client()

    async with session_scope() as session:
        if not await _claim(session, item_id):
            return
        item = await session.get(Item, item_id)
        assert item is not None
        channel = await session.get(Channel, item.channel_id)
        if channel is None:
            item.status = ItemStatus.FAILED
            item.error = "channel deleted"
            return

        # ── fuzzy dedup ──────────────────────────────────────────────────────
        norm = normalize_text(item.orig_text)
        embedding = await automation.embed(norm, session=session, item_id=item.id)
        if embedding is not None:
            item.embedding = encode_embedding(embedding)

        dup = await find_fuzzy_duplicate(
            session, item.channel_id, item.orig_text, embedding, exclude_item_id=item.id
        )
        if dup is not None:
            item.status = ItemStatus.DUPLICATE
            item.error = f"duplicate of item {dup[0]} (sim={dup[1]:.3f})"
            logger.info("Item {} dropped as duplicate of {}", item.id, dup[0])
            return

        # ── automation pipeline ──────────────────────────────────────────────────────
        source = await session.get(Source, item.source_id) if item.source_id else None
        source_title = source.display_name if source else None

        result = await run_pipeline(
            session, channel, item.orig_text, item.url, source_title, item_id=item.id
        )
        item.processed_text = result.text
        item.ai_failed = result.ai_failed
        item.error = result.error
        item.status = ItemStatus.QUEUED
        logger.info(
            "Item {} processed for channel {} (ai_failed={})",
            item.id, channel.title, result.ai_failed,
        )


async def process_tick(bot: Bot) -> None:
    async with session_scope() as session:
        ids = (
            (
                await session.execute(
                    select(Item.id)
                    .where(Item.status == ItemStatus.NEW)
                    .order_by(Item.created_at.asc())
                    .limit(BATCH_SIZE)
                )
            )
            .scalars()
            .all()
        )
    if not ids:
        return

    for item_id in ids:  # sequential: keeps automation rate usage predictable
        try:
            await _process_one(item_id)
            failure_tracker.ok("process")
        except Exception as exc:  # noqa: BLE001
            logger.exception("Processing item {} crashed", item_id)
            async with session_scope() as session:
                item = await session.get(Item, item_id)
                if item and item.status in (ItemStatus.NEW, ItemStatus.PROCESSED):
                    item.status = ItemStatus.FAILED
                    item.error = str(exc)[:1000]
            await failure_tracker.failed("process", bot, str(exc))
