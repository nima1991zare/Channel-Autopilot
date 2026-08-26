"""Housekeeping: expire stale drafts, unstick crashed publishes, prune media."""

from __future__ import annotations

import time
from datetime import timedelta
from pathlib import Path

from aiogram import Bot
from loguru import logger
from sqlalchemy import select

from bot.config import get_settings
from bot.db import session_scope
from bot.locales import t
from bot.models import Item, ItemStatus
from bot.models.base import utcnow

DRAFT_TTL = timedelta(hours=24)
PUBLISHING_STUCK_TTL = timedelta(minutes=15)
MEDIA_TTL_DAYS = 30


async def _expire_drafts(bot: Bot) -> None:
    """Drafts pending approval for >24h are rejected and previews annotated."""
    cutoff = utcnow() - DRAFT_TTL
    async with session_scope() as session:
        stale = (
            (
                await session.execute(
                    select(Item).where(
                        Item.status == ItemStatus.PENDING_APPROVAL,
                        Item.pending_since < cutoff,
                    )
                )
            )
            .scalars()
            .all()
        )
        for item in stale:
            item.status = ItemStatus.REJECTED
            item.error = "draft expired (24h)"
            for admin_id, msg_id in (item.approval_msgs or {}).items():
                try:
                    await bot.edit_message_reply_markup(int(admin_id), msg_id, reply_markup=None)
                    await bot.send_message(
                        int(admin_id),
                        t("approval.expired", item=item.id),
                        reply_to_message_id=msg_id,
                    )
                except Exception:  # noqa: BLE001 — message may be gone
                    pass
            logger.info("Draft {} expired", item.id)


async def _unstick_publishing() -> None:
    """If the process died mid-publish, return claimed items to the queue."""
    cutoff = utcnow() - PUBLISHING_STUCK_TTL
    async with session_scope() as session:
        stuck = (
            (
                await session.execute(
                    select(Item).where(
                        Item.status == ItemStatus.PUBLISHING, Item.created_at < cutoff
                    )
                )
            )
            .scalars()
            .all()
        )
        for item in stuck:
            # only items that never got a published timestamp are truly stuck
            if item.published_at is None:
                item.status = ItemStatus.QUEUED
                logger.warning("Unstuck item {} (was mid-publish)", item.id)


def _prune_media() -> None:
    media_dir = Path(get_settings().media_dir)
    if not media_dir.is_dir():
        return
    cutoff_ts = time.time() - MEDIA_TTL_DAYS * 86400
    removed = 0
    for f in media_dir.iterdir():
        try:
            if f.is_file() and f.stat().st_mtime < cutoff_ts:
                f.unlink()
                removed += 1
        except OSError:
            pass
    if removed:
        logger.info("Pruned {} old media files", removed)


async def cleanup_tick(bot: Bot) -> None:
    await _expire_drafts(bot)
    await _unstick_publishing()
    _prune_media()
