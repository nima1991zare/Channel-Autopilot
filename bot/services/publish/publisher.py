"""Send posts to Telegram channels (or admin previews in APPROVAL/DRY_RUN mode).

Handles:
  * media (photos/video, local files or URLs) with processed caption
  * optional PNG watermark on images
  * 4096/1024 char limits (split / graceful trim)
  * flood control (TelegramRetryAfter → wait retry_after and retry)
  * missing channel admin rights → clear admin notification, item marked failed
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from aiogram import Bot
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramRetryAfter,
)
from aiogram.types import BufferedInputFile, FSInputFile, URLInputFile
from loguru import logger
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import get_settings
from bot.locales import t
from bot.models import Channel, Item, ItemStatus
from bot.models.base import utcnow
from bot.notify import notify_admins
from bot.services.ingest.base import make_http_client
from bot.services.publish.formatting import (
    CAPTION_LIMIT,
    split_for_telegram,
    trim_caption,
)
from bot.services.publish.watermark import apply_watermark

FLOOD_RETRIES = 3


class PublishError(RuntimeError):
    pass


async def _photo_input(path_or_url: str, watermark: bool) -> object:
    """Build an aiogram photo input, applying the watermark if requested."""
    if not watermark:
        if path_or_url.startswith("http"):
            return URLInputFile(path_or_url)
        return FSInputFile(path_or_url)

    if path_or_url.startswith("http"):
        async with make_http_client() as client:
            resp = await client.get(path_or_url)
            resp.raise_for_status()
            raw = resp.content
    else:
        raw = await asyncio.to_thread(Path(path_or_url).read_bytes)
    stamped = await apply_watermark(raw)
    return BufferedInputFile(stamped, filename="photo.jpg")


async def _send_with_flood_control(coro_factory, description: str):  # type: ignore[no-untyped-def]
    """Run a send coroutine, honouring Telegram's retry_after on flood waits."""
    for attempt in range(FLOOD_RETRIES):
        try:
            return await coro_factory()
        except TelegramRetryAfter as exc:
            wait = exc.retry_after + 1
            logger.warning("Flood wait {}s while sending {} (attempt {})", wait, description, attempt + 1)
            await asyncio.sleep(wait)
    raise PublishError(f"Still flood-limited after {FLOOD_RETRIES} attempts: {description}")


async def _send_post(bot: Bot, chat_id: int, text: str, media: dict | None, watermark: bool) -> int:
    """Send text or media post; returns the (first) message id."""
    photos = (media or {}).get("photos") or []
    video = (media or {}).get("video")

    if photos:
        photo = await _photo_input(photos[0], watermark)
        msg = await _send_with_flood_control(
            lambda: bot.send_photo(chat_id, photo, caption=trim_caption(text, CAPTION_LIMIT)),
            f"photo->{chat_id}",
        )
        return msg.message_id

    if video:
        video_input = URLInputFile(video) if str(video).startswith("http") else FSInputFile(video)
        msg = await _send_with_flood_control(
            lambda: bot.send_video(chat_id, video_input, caption=trim_caption(text, CAPTION_LIMIT)),
            f"video->{chat_id}",
        )
        return msg.message_id

    first_id: int | None = None
    for chunk in split_for_telegram(text):
        msg = await _send_with_flood_control(
            lambda c=chunk: bot.send_message(chat_id, c, disable_web_page_preview=False),
            f"text->{chat_id}",
        )
        if first_id is None:
            first_id = msg.message_id
    assert first_id is not None
    return first_id


async def publish_item(bot: Bot, session: AsyncSession, item: Item, channel: Channel) -> bool:
    """Publish one item. Returns True on success. Marks item state accordingly."""
    settings = get_settings()
    text = item.processed_text or item.orig_text
    target_desc = f"item {item.id} -> channel {channel.title!r}"

    try:
        if settings.dry_run:
            preview = t("dry_run.prefix", channel=channel.title) + "\n\n" + text
            await notify_admins(bot, preview, disable_web_page_preview=True)
            msg_id = 0
            logger.info("[DRY RUN] {}", target_desc)
        else:
            msg_id = await _send_post(
                bot, channel.tg_channel_id, text, item.orig_media, channel.watermark_enabled
            )
            logger.info("Published {} (msg_id={})", target_desc, msg_id)

        item.status = ItemStatus.PUBLISHED
        item.published_msg_id = msg_id or None
        item.published_at = utcnow()
        return True

    except TelegramForbiddenError:
        item.status = ItemStatus.FAILED
        item.error = "bot has no access to channel"
        await notify_admins(bot, t("alert.no_rights", channel=channel.title))
    except TelegramBadRequest as exc:
        item.status = ItemStatus.FAILED
        item.error = f"bad request: {exc}"[:1000]
        if "not enough rights" in str(exc).lower() or "chat not found" in str(exc).lower():
            await notify_admins(bot, t("alert.no_rights", channel=channel.title))
        else:
            await notify_admins(bot, t("alert.publish_failed", item=item.id, error=str(exc)[:300]))
        logger.error("Publish failed for {}: {}", target_desc, exc)
    except (PublishError, Exception) as exc:  # noqa: BLE001
        item.status = ItemStatus.FAILED
        item.error = str(exc)[:1000]
        await notify_admins(bot, t("alert.publish_failed", item=item.id, error=str(exc)[:300]))
        logger.exception("Publish failed for {}", target_desc)
    return False


async def send_approval_preview(bot: Bot, session: AsyncSession, item: Item, channel: Channel) -> None:
    """Send a draft preview with inline buttons to every admin."""
    from bot.keyboards import approval_kb  # local import avoids a cycle

    header = t(
        "approval.header",
        channel=channel.title,
        item=item.id,
        note=(" — " + t("item.ai_failed_note")) if item.ai_failed else "",
    )
    body = item.processed_text or item.orig_text
    preview = f"{header}\n\n{body}"

    sent: dict[str, int] = {}
    for admin_id in get_settings().admin_ids:
        try:
            msg = await bot.send_message(
                admin_id,
                preview[:4000],
                reply_markup=approval_kb(item.id),
                disable_web_page_preview=True,
            )
            sent[str(admin_id)] = msg.message_id
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not send approval preview to {}: {}", admin_id, exc)

    item.status = ItemStatus.PENDING_APPROVAL
    item.pending_since = utcnow()
    item.approval_msgs = sent
    logger.info("Approval preview for item {} sent to {} admin(s)", item.id, len(sent))
