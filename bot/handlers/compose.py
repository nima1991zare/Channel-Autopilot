"""Manual 'post now' composer: pick a channel, send text or a photo, confirm."""

from __future__ import annotations

import html
import time

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from bot.config import get_settings
from bot.db import session_scope
from bot.handlers.common import ComposeForm
from bot.keyboards import ComposeCb, compose_channels_kb
from bot.keyboards.builders import compose_confirm_kb
from bot.locales import t
from bot.models import Channel, Item, ItemStatus
from bot.models.audit import audit
from bot.models.base import utcnow
from bot.notify import notify_admins
from bot.services.publish import publish_item
from bot.utils import content_hash

router = Router(name="compose")


@router.callback_query(ComposeCb.filter(F.action == "start"))
async def compose_start(cq: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    async with session_scope() as session:
        channels = (
            (await session.execute(select(Channel).where(Channel.enabled.is_(True))))
            .scalars()
            .all()
        )
    if not channels:
        await cq.answer(t("dash.no_channels"), show_alert=True)
        return
    await cq.message.answer(t("compose.pick_channel"), reply_markup=compose_channels_kb(channels))
    await cq.answer()


@router.callback_query(ComposeCb.filter(F.action == "pick"))
async def compose_pick(cq: CallbackQuery, callback_data: ComposeCb, state: FSMContext) -> None:
    await state.set_state(ComposeForm.waiting_content)
    await state.update_data(channel_id=callback_data.channel_id)
    await cq.message.answer(t("compose.send_content"))
    await cq.answer()


@router.message(ComposeForm.waiting_content, F.text | F.photo)
async def compose_content(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    channel_id = data["channel_id"]

    try:
        text = message.html_text
    except (TypeError, AttributeError):
        text = message.text or message.caption or ""
    photo_id = message.photo[-1].file_id if message.photo else None
    if not text.strip() and not photo_id:
        await message.answer(t("compose.send_content"))
        return

    await state.update_data(text=text, photo_id=photo_id)
    preview = t("compose.preview") + "\n\n" + text
    await message.answer(
        preview[:4000],
        reply_markup=compose_confirm_kb(channel_id),
        disable_web_page_preview=True,
    )


@router.callback_query(ComposeCb.filter(F.action == "confirm"))
async def compose_confirm(cq: CallbackQuery, callback_data: ComposeCb, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    text: str = data.get("text", "")
    photo_id: str | None = data.get("photo_id")
    await state.clear()

    async with session_scope() as session:
        channel = await session.get(Channel, callback_data.channel_id)
        if channel is None:
            await cq.answer(t("common.not_found"), show_alert=True)
            return

        item = Item(
            source_id=None,
            channel_id=channel.id,
            orig_text=text or "(photo)",
            url=None,
            content_hash=content_hash(f"manual:{time.time()}:{text}", None),
            status=ItemStatus.PUBLISHING,
            processed_text=text,
        )
        session.add(item)
        await session.flush()
        await audit(session, cq.from_user.id, "compose", {"item": item.id, "channel": channel.id})

        if photo_id:
            # manual photo posts: send by file_id directly (honours DRY_RUN)
            try:
                if get_settings().dry_run:
                    await notify_admins(bot, t("dry_run.prefix", channel=channel.title) + "\n\n" + text)
                    msg_id = 0
                else:
                    msg = await bot.send_photo(
                        channel.tg_channel_id, photo_id, caption=text[:1024] or None
                    )
                    msg_id = msg.message_id
                item.status = ItemStatus.PUBLISHED
                item.published_msg_id = msg_id or None
                item.published_at = utcnow()
                ok = True
            except Exception as exc:  # noqa: BLE001
                item.status = ItemStatus.FAILED
                item.error = str(exc)[:1000]
                ok = False
        else:
            ok = await publish_item(bot, session, item, channel)

    note = t("compose.done") if ok else t("compose.failed")
    await cq.answer(note, show_alert=not ok)
    try:
        await cq.message.edit_text(html.escape(note))
    except Exception:  # noqa: BLE001
        pass


@router.callback_query(ComposeCb.filter(F.action == "cancel"))
async def compose_cancel(cq: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await cq.answer(t("common.cancelled"))
    try:
        await cq.message.edit_text(t("common.cancelled"))
    except Exception:  # noqa: BLE001
        pass
