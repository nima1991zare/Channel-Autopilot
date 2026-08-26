"""Channel management: add/remove channels, mode, tone, language, schedule,
caps, quiet hours, watermark and per-step pipeline toggles."""

from __future__ import annotations

import html

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import select

from bot.db import session_scope
from bot.handlers.common import ChannelForm, describe_schedule, parse_schedule
from bot.keyboards import (
    ChanCb,
    NavCb,
    PipeCb,
    back_kb,
    channel_menu_kb,
    channels_list_kb,
    confirm_delete_kb,
    pipeline_kb,
)
from bot.locales import t
from bot.models import Channel, ChannelMode, default_pipeline
from bot.models.audit import audit

router = Router(name="channels")

HASHTAG_CYCLE = [0, 1, 2, 3, 4, 5]
SUMMARY_LEN_CYCLE = [200, 300, 400, 600, 800]


def _channel_text(ch: Channel) -> str:
    tone = (ch.tone_prompt or t("channel.tone_default"))[:200]
    return t(
        "channel.detail",
        title=html.escape(ch.title),
        tg_id=ch.tg_channel_id,
        mode=ch.mode,
        lang=ch.target_lang,
        schedule=describe_schedule(ch.schedule),
        quiet=ch.quiet_hours or "—",
        cap=ch.max_per_day,
        tone=html.escape(tone),
    )


async def _render_menu(cq: CallbackQuery, channel_id: int) -> None:
    async with session_scope() as session:
        ch = await session.get(Channel, channel_id)
    if ch is None:
        await cq.answer(t("common.not_found"), show_alert=True)
        return
    try:
        await cq.message.edit_text(_channel_text(ch), reply_markup=channel_menu_kb(ch))
    except TelegramBadRequest:
        pass
    await cq.answer()


# ── list / open ──────────────────────────────────────────────────────────────


@router.callback_query(NavCb.filter(F.to == "channels"))
async def list_channels(cq: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    async with session_scope() as session:
        channels = (await session.execute(select(Channel).order_by(Channel.id))).scalars().all()
    await cq.message.edit_text(t("channel.list_title"), reply_markup=channels_list_kb(channels))
    await cq.answer()


@router.callback_query(ChanCb.filter(F.action == "open"))
async def open_channel(cq: CallbackQuery, callback_data: ChanCb, state: FSMContext) -> None:
    await state.clear()
    await _render_menu(cq, callback_data.id)


# ── add channel ──────────────────────────────────────────────────────────────


@router.callback_query(ChanCb.filter(F.action == "add"))
async def add_channel_start(cq: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(ChannelForm.waiting_channel)
    await cq.message.answer(t("channel.add_prompt"), reply_markup=back_kb("channels"))
    await cq.answer()


@router.message(ChannelForm.waiting_channel)
async def add_channel_finish(message: Message, state: FSMContext, bot: Bot) -> None:
    ref: str | int | None = None
    if message.forward_from_chat is not None:
        ref = message.forward_from_chat.id
    elif message.text:
        raw = message.text.strip()
        ref = int(raw) if raw.lstrip("-").isdigit() else raw if raw.startswith("@") else "@" + raw

    if ref is None:
        await message.answer(t("channel.add_prompt"))
        return

    try:
        chat = await bot.get_chat(ref)
        me = await bot.get_chat_member(chat.id, (await bot.me()).id)
        can_post = getattr(me, "can_post_messages", None)
        if me.status not in ("administrator", "creator") or can_post is False:
            await message.answer(t("channel.not_admin", title=html.escape(chat.title or str(ref))))
            return
    except TelegramBadRequest as exc:
        await message.answer(t("channel.resolve_failed", error=html.escape(str(exc)[:200])))
        return

    async with session_scope() as session:
        existing = await session.scalar(
            select(Channel).where(Channel.tg_channel_id == chat.id)
        )
        if existing:
            await message.answer(t("channel.already_added", title=html.escape(existing.title)))
            await state.clear()
            return
        ch = Channel(
            tg_channel_id=chat.id,
            title=chat.title or str(chat.id),
            pipeline=default_pipeline(),
        )
        session.add(ch)
        await session.flush()
        await audit(session, message.from_user.id, "add_channel", {"tg_id": chat.id})
        ch_id = ch.id
        title = ch.title

    await state.clear()
    await message.answer(t("channel.added", title=html.escape(title)))
    async with session_scope() as session:
        ch = await session.get(Channel, ch_id)
        await message.answer(_channel_text(ch), reply_markup=channel_menu_kb(ch))


# ── simple toggles ───────────────────────────────────────────────────────────


@router.callback_query(ChanCb.filter(F.action.in_({"mode", "toggle", "wm"})))
async def channel_toggles(cq: CallbackQuery, callback_data: ChanCb) -> None:
    async with session_scope() as session:
        ch = await session.get(Channel, callback_data.id)
        if ch is None:
            await cq.answer(t("common.not_found"), show_alert=True)
            return
        if callback_data.action == "mode":
            ch.mode = (
                ChannelMode.AUTO if ch.mode == ChannelMode.APPROVAL else ChannelMode.APPROVAL
            )
        elif callback_data.action == "toggle":
            ch.enabled = not ch.enabled
        elif callback_data.action == "wm":
            ch.watermark_enabled = not ch.watermark_enabled
        await audit(session, cq.from_user.id, f"channel_{callback_data.action}", {"id": ch.id})
    await _render_menu(cq, callback_data.id)


# ── text-input settings (FSM) ────────────────────────────────────────────────

_PROMPTS = {
    "tone": (ChannelForm.waiting_tone, "channel.tone_prompt_ask"),
    "lang": (ChannelForm.waiting_lang, "channel.lang_ask"),
    "schedule": (ChannelForm.waiting_schedule, "channel.schedule_ask"),
    "quiet": (ChannelForm.waiting_quiet, "channel.quiet_ask"),
    "cap": (ChannelForm.waiting_cap, "channel.cap_ask"),
}


@router.callback_query(ChanCb.filter(F.action.in_(set(_PROMPTS))))
async def channel_setting_start(
    cq: CallbackQuery, callback_data: ChanCb, state: FSMContext
) -> None:
    fsm_state, prompt_key = _PROMPTS[callback_data.action]
    await state.set_state(fsm_state)
    await state.update_data(channel_id=callback_data.id)
    await cq.message.answer(t(prompt_key), reply_markup=back_kb("channels"))
    await cq.answer()


async def _apply_setting(message: Message, state: FSMContext, setter) -> None:  # type: ignore[no-untyped-def]
    data = await state.get_data()
    channel_id = data.get("channel_id")
    async with session_scope() as session:
        ch = await session.get(Channel, channel_id)
        if ch is None:
            await message.answer(t("common.not_found"))
            await state.clear()
            return
        error = setter(ch, (message.text or "").strip())
        if error:
            await message.answer(error)
            return
        await audit(session, message.from_user.id, "channel_setting", {"id": ch.id})
        text, kb = _channel_text(ch), channel_menu_kb(ch)
    await state.clear()
    await message.answer(t("common.saved"))
    await message.answer(text, reply_markup=kb)


@router.message(ChannelForm.waiting_tone)
async def set_tone(message: Message, state: FSMContext) -> None:
    def setter(ch: Channel, value: str) -> str | None:
        ch.tone_prompt = None if value == "-" else value
        return None

    await _apply_setting(message, state, setter)


@router.message(ChannelForm.waiting_lang)
async def set_lang(message: Message, state: FSMContext) -> None:
    def setter(ch: Channel, value: str) -> str | None:
        if not (2 <= len(value) <= 5):
            return t("channel.lang_invalid")
        ch.target_lang = value.lower()
        return None

    await _apply_setting(message, state, setter)


@router.message(ChannelForm.waiting_schedule)
async def set_schedule(message: Message, state: FSMContext) -> None:
    def setter(ch: Channel, value: str) -> str | None:
        schedule = parse_schedule(value)
        if schedule is None:
            return t("channel.schedule_invalid")
        ch.schedule = schedule
        return None

    await _apply_setting(message, state, setter)


@router.message(ChannelForm.waiting_quiet)
async def set_quiet(message: Message, state: FSMContext) -> None:
    def setter(ch: Channel, value: str) -> str | None:
        if value.lower() in ("off", "-"):
            ch.quiet_hours = None
            return None
        parts = value.split("-")
        if len(parts) == 2 and all(len(p.strip()) == 5 and ":" in p for p in parts):
            ch.quiet_hours = value.replace(" ", "")
            return None
        return t("channel.quiet_invalid")

    await _apply_setting(message, state, setter)


@router.message(ChannelForm.waiting_cap)
async def set_cap(message: Message, state: FSMContext) -> None:
    def setter(ch: Channel, value: str) -> str | None:
        if not value.isdigit() or not (1 <= int(value) <= 200):
            return t("channel.cap_invalid")
        ch.max_per_day = int(value)
        return None

    await _apply_setting(message, state, setter)


# ── pipeline toggles ─────────────────────────────────────────────────────────


@router.callback_query(ChanCb.filter(F.action == "pipeline"))
async def open_pipeline(cq: CallbackQuery, callback_data: ChanCb) -> None:
    async with session_scope() as session:
        ch = await session.get(Channel, callback_data.id)
    if ch is None:
        await cq.answer(t("common.not_found"), show_alert=True)
        return
    await cq.message.edit_text(t("channel.pipeline_title"), reply_markup=pipeline_kb(ch))
    await cq.answer()


@router.callback_query(PipeCb.filter())
async def toggle_pipeline(cq: CallbackQuery, callback_data: PipeCb) -> None:
    async with session_scope() as session:
        ch = await session.get(Channel, callback_data.channel_id)
        if ch is None:
            await cq.answer(t("common.not_found"), show_alert=True)
            return
        pipe = default_pipeline()
        pipe.update(ch.pipeline or {})
        step = callback_data.step
        if step == "hashtags":
            idx = HASHTAG_CYCLE.index(pipe["hashtags"]) if pipe["hashtags"] in HASHTAG_CYCLE else 0
            pipe["hashtags"] = HASHTAG_CYCLE[(idx + 1) % len(HASHTAG_CYCLE)]
        elif step == "summary_len":
            cur = pipe["summary_len"]
            idx = SUMMARY_LEN_CYCLE.index(cur) if cur in SUMMARY_LEN_CYCLE else 1
            pipe["summary_len"] = SUMMARY_LEN_CYCLE[(idx + 1) % len(SUMMARY_LEN_CYCLE)]
        else:
            pipe[step] = not bool(pipe.get(step))
        ch.pipeline = pipe
        await audit(session, cq.from_user.id, "channel_pipeline", {"id": ch.id, "step": step})
        kb = pipeline_kb(ch)
    try:
        await cq.message.edit_reply_markup(reply_markup=kb)
    except TelegramBadRequest:
        pass
    await cq.answer()


# ── delete ───────────────────────────────────────────────────────────────────


@router.callback_query(ChanCb.filter(F.action == "delete"))
async def delete_channel_ask(cq: CallbackQuery, callback_data: ChanCb) -> None:
    await cq.message.edit_text(
        t("channel.delete_confirm"), reply_markup=confirm_delete_kb("channel", callback_data.id)
    )
    await cq.answer()


@router.callback_query(ChanCb.filter(F.action == "delete_yes"))
async def delete_channel_do(cq: CallbackQuery, callback_data: ChanCb, state: FSMContext) -> None:
    async with session_scope() as session:
        ch = await session.get(Channel, callback_data.id)
        if ch is not None:
            await audit(session, cq.from_user.id, "delete_channel", {"id": ch.id, "title": ch.title})
            await session.delete(ch)
    await cq.answer(t("channel.deleted"))
    await list_channels(cq, state)
