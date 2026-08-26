"""Publishing job: per-channel schedule evaluation and queue dispatch.

Schedule semantics (Channel.schedule JSON):
  {"mode": "interval", "minutes": 60}       → a slot every N minutes
  {"mode": "fixed", "times": ["09:00", …]}  → slots at fixed local times

At each slot the highest-priority QUEUED item is dispatched:
  * mode AUTO      → published directly (unless the automation failed for that item —
                     those always go to the approval queue as drafts)
  * mode APPROVAL  → sent to admins as a draft with inline buttons

Constraints respected: quiet hours, max posts/day.
Fixed times & quiet hours use the server's LOCAL time (set TZ in docker).
Idempotency: items are claimed via optimistic status transition
QUEUED → PUBLISHING; the tick runs with max_instances=1.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from aiogram import Bot
from loguru import logger
from sqlalchemy import func, select, update

from bot.db import session_scope
from bot.models import Channel, ChannelMode, Item, ItemStatus, Source
from bot.models.base import utcnow
from bot.notify import failure_tracker
from bot.services.publish import publish_item, send_approval_preview
from bot.utils import in_quiet_hours


def _slot_due(channel: Channel, now_local: datetime) -> bool:
    schedule = channel.schedule or {}
    mode = schedule.get("mode", "interval")
    last = channel.last_slot_at  # naive UTC

    if mode == "fixed":
        times = schedule.get("times") or []
        if now_local.strftime("%H:%M") not in times:
            return False
        # don't fire twice within the same minute
        return last is None or (utcnow() - last) >= timedelta(seconds=61)

    minutes = max(1, int(schedule.get("minutes", 60)))
    return last is None or (utcnow() - last) >= timedelta(minutes=minutes)


async def _posts_today(session, channel_id: int) -> int:  # type: ignore[no-untyped-def]
    day_start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    return (
        await session.scalar(
            select(func.count(Item.id)).where(
                Item.channel_id == channel_id,
                Item.status == ItemStatus.PUBLISHED,
                Item.published_at >= day_start,
            )
        )
    ) or 0


async def _pick_item(session, channel_id: int) -> Item | None:  # type: ignore[no-untyped-def]
    """Highest priority = source weight (desc), then recency (newest first)."""
    stmt = (
        select(Item)
        .outerjoin(Source, Item.source_id == Source.id)
        .where(Item.channel_id == channel_id, Item.status == ItemStatus.QUEUED)
        .order_by(func.coalesce(Source.weight, 1).desc(), Item.created_at.desc())
        .limit(1)
    )
    return (await session.execute(stmt)).scalars().first()


async def _dispatch_channel(bot: Bot, channel_id: int) -> None:
    now_local = datetime.now()

    async with session_scope() as session:
        channel = await session.get(Channel, channel_id)
        if channel is None or not channel.enabled:
            return
        if in_quiet_hours(now_local, channel.quiet_hours):
            return
        if not _slot_due(channel, now_local):
            return
        if await _posts_today(session, channel.id) >= channel.max_per_day:
            return

        item = await _pick_item(session, channel.id)
        if item is None:
            return  # slot not consumed — next item publishes as soon as it exists

        # optimistic claim → safe against overlapping runs
        claimed = await session.execute(
            update(Item)
            .where(Item.id == item.id, Item.status == ItemStatus.QUEUED)
            .values(status=ItemStatus.PUBLISHING)
        )
        if not claimed.rowcount:
            return

        channel.last_slot_at = utcnow()
        item_id = item.id

    # do the (slow) Telegram I/O in a fresh transaction
    async with session_scope() as session:
        item = await session.get(Item, item_id)
        channel = await session.get(Channel, channel_id)
        if item is None or channel is None:
            return
        if channel.mode == ChannelMode.AUTO and not item.ai_failed:
            await publish_item(bot, session, item, channel)
        else:
            # APPROVAL mode — and automation-failed drafts even in AUTO mode
            await send_approval_preview(bot, session, item, channel)


async def publish_tick(bot: Bot) -> None:
    async with session_scope() as session:
        channel_ids = (
            (await session.execute(select(Channel.id).where(Channel.enabled.is_(True))))
            .scalars()
            .all()
        )

    for channel_id in channel_ids:
        try:
            await _dispatch_channel(bot, channel_id)
            failure_tracker.ok(f"publish:{channel_id}")
        except Exception as exc:  # noqa: BLE001 — one channel must not block others
            logger.exception("Publish dispatch failed for channel {}", channel_id)
            await failure_tracker.failed(f"publish:{channel_id}", bot, str(exc))
