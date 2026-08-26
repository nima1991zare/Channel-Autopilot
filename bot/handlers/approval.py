"""Approval queue: browse, approve (publish), edit, reject drafts."""

from __future__ import annotations

import html

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from loguru import logger
from sqlalchemy import func, select, update

from bot.db import session_scope
from bot.handlers.common import EditForm
from bot.keyboards import AppCb, NavCb, approval_kb, queue_kb
from bot.locales import t
from bot.models import Channel, Item, ItemStatus, Source
from bot.models.audit import audit
from bot.services.publish import publish_item, send_approval_preview

router = Router(name="approval")


async def _clear_previews(bot: Bot, item: Item, note: str) -> None:
    """Remove buttons from all admin preview messages and append the outcome."""
    for admin_id, msg_id in (item.approval_msgs or {}).items():
        try:
            await bot.edit_message_reply_markup(int(admin_id), msg_id, reply_markup=None)
            await bot.send_message(int(admin_id), note, reply_to_message_id=msg_id)
        except TelegramBadRequest:
            pass
        except Exception as exc:  # noqa: BLE001
            logger.debug("Preview cleanup failed for admin {}: {}", admin_id, exc)


# ── queue overview ───────────────────────────────────────────────────────────


@router.callback_query(NavCb.filter(F.to == "queue"))
async def queue_overview(cq: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    lines = [t("queue.title")]
    rows: list[tuple[int, str, int]] = []
    async with session_scope() as session:
        channels = (await session.execute(select(Channel).order_by(Channel.id))).scalars().all()
        for ch in channels:
            queued = (
                await session.scalar(
                    select(func.count(Item.id)).where(
                        Item.channel_id == ch.id, Item.status == ItemStatus.QUEUED
                    )
                )
            ) or 0
            pending = (
                await session.scalar(
                    select(func.count(Item.id)).where(
                        Item.channel_id == ch.id, Item.status == ItemStatus.PENDING_APPROVAL
                    )
                )
            ) or 0
            lines.append(
                t(
                    "queue.row",
                    title=html.escape(ch.title),
                    queued=queued,
                    pending=pending,
                )
            )
            rows.append((ch.id, ch.title, queued))
    await cq.message.edit_text("\n".join(lines), reply_markup=queue_kb(rows))
    await cq.answer()


@router.callback_query(AppCb.filter(F.action == "next"))
async def send_next_draft(cq: CallbackQuery, callback_data: AppCb, bot: Bot) -> None:
    """Force-send the next queued item of a channel as an approval draft."""
    channel_id = callback_data.item_id  # reused field: channel id here
    async with session_scope() as session:
        item = (
            (
                await session.execute(
                    select(Item)
                    .outerjoin(Source, Item.source_id == Source.id)
                    .where(Item.channel_id == channel_id, Item.status == ItemStatus.QUEUED)
                    .order_by(func.coalesce(Source.weight, 1).desc(), Item.created_at.desc())
                    .limit(1)
                )
            )
            .scalars()
            .first()
        )
        if item is None:
            await cq.answer(t("queue.empty"), show_alert=True)
            return
        claimed = await session.execute(
            update(Item)
            .where(Item.id == item.id, Item.status == ItemStatus.QUEUED)
            .values(status=ItemStatus.PUBLISHING)
        )
        if not claimed.rowcount:
            await cq.answer(t("queue.empty"), show_alert=True)
            return
        item_id = item.id

    async with session_scope() as session:
        item = await session.get(Item, item_id)
        channel = await session.get(Channel, channel_id)
        if item and channel:
            await send_approval_preview(bot, session, item, channel)
    await cq.answer(t("queue.draft_sent"))


# ── approve / reject ─────────────────────────────────────────────────────────


@router.callback_query(AppCb.filter(F.action == "publish"))
async def approve_publish(cq: CallbackQuery, callback_data: AppCb, bot: Bot) -> None:
    async with session_scope() as session:
        item = await session.get(Item, callback_data.item_id)
        if item is None or item.status != ItemStatus.PENDING_APPROVAL:
            await cq.answer(t("approval.gone"), show_alert=True)
            return
        channel = await session.get(Channel, item.channel_id)
        if channel is None:
            await cq.answer(t("common.not_found"), show_alert=True)
            return
        ok = await publish_item(bot, session, item, channel)
        await audit(session, cq.from_user.id, "approve", {"item": item.id, "ok": ok})
        note = t("approval.published", item=item.id) if ok else t(
            "approval.publish_failed", item=item.id
        )
        item_snapshot = item

    await _clear_previews(bot, item_snapshot, note)
    await cq.answer(note[:190])


@router.callback_query(AppCb.filter(F.action == "reject"))
async def reject_draft(cq: CallbackQuery, callback_data: AppCb, bot: Bot) -> None:
    async with session_scope() as session:
        item = await session.get(Item, callback_data.item_id)
        if item is None or item.status != ItemStatus.PENDING_APPROVAL:
            await cq.answer(t("approval.gone"), show_alert=True)
            return
        item.status = ItemStatus.REJECTED
        await audit(session, cq.from_user.id, "reject", {"item": item.id})
        item_snapshot = item

    await _clear_previews(bot, item_snapshot, t("approval.rejected", item=item_snapshot.id))
    await cq.answer(t("approval.rejected_short"))


# ── edit flow ────────────────────────────────────────────────────────────────


@router.callback_query(AppCb.filter(F.action == "edit"))
async def edit_start(cq: CallbackQuery, callback_data: AppCb, state: FSMContext) -> None:
    async with session_scope() as session:
        item = await session.get(Item, callback_data.item_id)
        if item is None or item.status != ItemStatus.PENDING_APPROVAL:
            await cq.answer(t("approval.gone"), show_alert=True)
            return
    await state.set_state(EditForm.waiting_text)
    await state.update_data(item_id=callback_data.item_id)
    await cq.message.answer(t("approval.edit_prompt", item=callback_data.item_id))
    await cq.answer()


@router.message(EditForm.waiting_text)
async def edit_finish(message: Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    item_id = data.get("item_id")
    try:
        new_text = message.html_text
    except (TypeError, AttributeError):
        new_text = message.text or ""
    if not new_text.strip():
        await message.answer(t("approval.edit_prompt", item=item_id))
        return

    async with session_scope() as session:
        item = await session.get(Item, item_id)
        if item is None or item.status != ItemStatus.PENDING_APPROVAL:
            await message.answer(t("approval.gone"))
            await state.clear()
            return
        item.processed_text = new_text
        item.ai_failed = False
        await audit(session, message.from_user.id, "edit_draft", {"item": item.id})
        channel = await session.get(Channel, item.channel_id)
        header = t("approval.header", channel=channel.title, item=item.id, note="")
        preview = f"{header}\n\n{new_text}"
        old_msgs = dict(item.approval_msgs or {})
        item_id_final = item.id

    # remove buttons from the old previews, send a fresh one to the editor
    for admin_id, msg_id in old_msgs.items():
        try:
            await bot.edit_message_reply_markup(int(admin_id), msg_id, reply_markup=None)
        except Exception:  # noqa: BLE001
            pass

    sent = await message.answer(
        preview[:4000], reply_markup=approval_kb(item_id_final), disable_web_page_preview=True
    )
    async with session_scope() as session:
        item = await session.get(Item, item_id_final)
        if item is not None:
            item.approval_msgs = {str(message.from_user.id): sent.message_id}
    await state.clear()
