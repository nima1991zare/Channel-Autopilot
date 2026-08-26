"""Source management: add/remove/pause sources, filters, intervals, weight,
and end-to-end test fetch (fetch → automation pipeline → preview to admin)."""

from __future__ import annotations

import html

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from loguru import logger
from sqlalchemy import select

from bot.config import get_settings
from bot.db import session_scope
from bot.handlers.common import SourceForm, parse_filters
from bot.keyboards import (
    ChanCb,
    SrcCb,
    back_kb,
    confirm_delete_kb,
    source_menu_kb,
    source_type_kb,
    sources_list_kb,
)
from bot.locales import t
from bot.models import Channel, Source, SourceType
from bot.models.audit import audit

router = Router(name="sources")

DEFAULT_INTERVALS = {SourceType.RSS: 10, SourceType.TELEGRAM: 10, SourceType.YOUTUBE: 30}


def _source_text(s: Source) -> str:
    filters = s.filters or {}
    inc = ", ".join(filters.get("include") or []) or "—"
    exc = ", ".join(filters.get("exclude") or []) or "—"
    return t(
        "source.detail",
        name=html.escape(s.display_name),
        type=s.type,
        url=html.escape(s.url_or_handle),
        interval=s.interval_minutes,
        weight=s.weight,
        include=html.escape(inc),
        exclude=html.escape(exc),
        last=s.last_fetched_at.strftime("%Y-%m-%d %H:%M") if s.last_fetched_at else "—",
        error=html.escape((s.last_error or "—")[:200]),
    )


async def _render_source(cq: CallbackQuery, source_id: int) -> None:
    async with session_scope() as session:
        s = await session.get(Source, source_id)
    if s is None:
        await cq.answer(t("common.not_found"), show_alert=True)
        return
    try:
        await cq.message.edit_text(_source_text(s), reply_markup=source_menu_kb(s))
    except TelegramBadRequest:
        pass
    await cq.answer()


# ── list / open ──────────────────────────────────────────────────────────────


@router.callback_query(ChanCb.filter(F.action == "sources"))
async def list_sources(cq: CallbackQuery, callback_data: ChanCb, state: FSMContext) -> None:
    await state.clear()
    async with session_scope() as session:
        ch = await session.get(Channel, callback_data.id)
        if ch is None:
            await cq.answer(t("common.not_found"), show_alert=True)
            return
        sources = (
            (await session.execute(select(Source).where(Source.channel_id == ch.id).order_by(Source.id)))
            .scalars()
            .all()
        )
    await cq.message.edit_text(
        t("source.list_title", title=html.escape(ch.title)),
        reply_markup=sources_list_kb(callback_data.id, sources),
    )
    await cq.answer()


@router.callback_query(SrcCb.filter(F.action == "open"))
async def open_source(cq: CallbackQuery, callback_data: SrcCb, state: FSMContext) -> None:
    await state.clear()
    await _render_source(cq, callback_data.id)


# ── add source ───────────────────────────────────────────────────────────────


@router.callback_query(SrcCb.filter(F.action == "add"))
async def add_source_start(cq: CallbackQuery, callback_data: SrcCb) -> None:
    await cq.message.edit_text(
        t("source.pick_type"), reply_markup=source_type_kb(callback_data.channel_id)
    )
    await cq.answer()


@router.callback_query(SrcCb.filter(F.action == "type"))
async def add_source_type(cq: CallbackQuery, callback_data: SrcCb, state: FSMContext) -> None:
    stype = callback_data.extra
    if stype == SourceType.TELEGRAM and not get_settings().telethon_enabled:
        await cq.answer(t("source.telethon_disabled"), show_alert=True)
        return
    await state.set_state(SourceForm.waiting_url)
    await state.update_data(channel_id=callback_data.channel_id, source_type=stype)
    await cq.message.answer(t(f"source.url_ask_{stype}"), reply_markup=back_kb("channels"))
    await cq.answer()


@router.message(SourceForm.waiting_url)
async def add_source_url(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    stype: str = data["source_type"]
    channel_id: int = data["channel_id"]
    url = (message.text or "").strip()
    if not url or (stype != SourceType.TELEGRAM and not url.startswith(("http", "@", "UC"))):
        await message.answer(t("source.url_invalid"))
        return

    async with session_scope() as session:
        source = Source(
            channel_id=channel_id,
            type=stype,
            url_or_handle=url,
            interval_minutes=DEFAULT_INTERVALS.get(stype, 10),
        )
        session.add(source)
        await session.flush()
        await audit(
            session, message.from_user.id, "add_source", {"channel": channel_id, "url": url}
        )
        text, kb = _source_text(source), source_menu_kb(source)

    await state.clear()
    await message.answer(t("source.added"))
    await message.answer(text, reply_markup=kb)


# ── toggles and numeric settings ─────────────────────────────────────────────


@router.callback_query(SrcCb.filter(F.action == "toggle"))
async def toggle_source(cq: CallbackQuery, callback_data: SrcCb) -> None:
    async with session_scope() as session:
        s = await session.get(Source, callback_data.id)
        if s is None:
            await cq.answer(t("common.not_found"), show_alert=True)
            return
        s.enabled = not s.enabled
        await audit(session, cq.from_user.id, "toggle_source", {"id": s.id, "enabled": s.enabled})
    await _render_source(cq, callback_data.id)


_ASK = {
    "interval": (SourceForm.waiting_interval, "source.interval_ask"),
    "weight": (SourceForm.waiting_weight, "source.weight_ask"),
    "filters": (SourceForm.waiting_filters, "source.filters_ask"),
}


@router.callback_query(SrcCb.filter(F.action.in_(set(_ASK))))
async def source_setting_start(cq: CallbackQuery, callback_data: SrcCb, state: FSMContext) -> None:
    fsm_state, prompt = _ASK[callback_data.action]
    await state.set_state(fsm_state)
    await state.update_data(source_id=callback_data.id)
    await cq.message.answer(t(prompt), reply_markup=back_kb("channels"))
    await cq.answer()


async def _apply_source_setting(message: Message, state: FSMContext, setter) -> None:  # type: ignore[no-untyped-def]
    data = await state.get_data()
    async with session_scope() as session:
        s = await session.get(Source, data.get("source_id"))
        if s is None:
            await message.answer(t("common.not_found"))
            await state.clear()
            return
        error = setter(s, message.text or "")
        if error:
            await message.answer(error)
            return
        await audit(session, message.from_user.id, "source_setting", {"id": s.id})
        text, kb = _source_text(s), source_menu_kb(s)
    await state.clear()
    await message.answer(t("common.saved"))
    await message.answer(text, reply_markup=kb)


@router.message(SourceForm.waiting_interval)
async def set_interval(message: Message, state: FSMContext) -> None:
    def setter(s: Source, value: str) -> str | None:
        value = value.strip()
        if not value.isdigit() or not (1 <= int(value) <= 10080):
            return t("source.interval_invalid")
        s.interval_minutes = int(value)
        return None

    await _apply_source_setting(message, state, setter)


@router.message(SourceForm.waiting_weight)
async def set_weight(message: Message, state: FSMContext) -> None:
    def setter(s: Source, value: str) -> str | None:
        value = value.strip()
        if not value.isdigit() or not (1 <= int(value) <= 100):
            return t("source.weight_invalid")
        s.weight = int(value)
        return None

    await _apply_source_setting(message, state, setter)


@router.message(SourceForm.waiting_filters)
async def set_filters(message: Message, state: FSMContext) -> None:
    def setter(s: Source, value: str) -> str | None:
        s.filters = parse_filters(value)
        return None

    await _apply_source_setting(message, state, setter)


# ── test fetch: end-to-end preview ───────────────────────────────────────────


@router.callback_query(SrcCb.filter(F.action == "test"))
async def test_fetch(cq: CallbackQuery, callback_data: SrcCb) -> None:
    from bot.jobs.fetch import fetch_source_items
    from bot.services.automation import run_pipeline
    from bot.services.ingest import matches_filters

    await cq.answer(t("source.test_running"))

    async with session_scope() as session:
        s = await session.get(Source, callback_data.id)
        if s is None:
            await cq.message.answer(t("common.not_found"))
            return
        channel = await session.get(Channel, s.channel_id)

    try:
        raw_items = await fetch_source_items(s)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Test fetch failed for source {}: {}", s.id, exc)
        await cq.message.answer(t("source.test_failed", error=html.escape(str(exc)[:300])))
        return

    candidates = [r for r in raw_items if matches_filters(r.text, s.filters)]
    if not candidates:
        await cq.message.answer(t("source.test_empty"))
        return

    raw = candidates[0]
    async with session_scope() as session:
        result = await run_pipeline(
            session, channel, raw.text, raw.url, s.display_name, item_id=None
        )

    header = t("source.test_result", name=html.escape(s.display_name))
    await cq.message.answer(f"{header}\n\n{result.text}"[:4000], disable_web_page_preview=True)


# ── delete ───────────────────────────────────────────────────────────────────


@router.callback_query(SrcCb.filter(F.action == "delete"))
async def delete_source_ask(cq: CallbackQuery, callback_data: SrcCb) -> None:
    await cq.message.edit_text(
        t("source.delete_confirm"),
        reply_markup=confirm_delete_kb("source", callback_data.id, callback_data.channel_id),
    )
    await cq.answer()


@router.callback_query(SrcCb.filter(F.action == "delete_yes"))
async def delete_source_do(cq: CallbackQuery, callback_data: SrcCb, state: FSMContext) -> None:
    async with session_scope() as session:
        s = await session.get(Source, callback_data.id)
        if s is not None:
            await audit(session, cq.from_user.id, "delete_source", {"id": s.id})
            await session.delete(s)
    await cq.answer(t("source.deleted"))
    await list_sources(cq, ChanCb(action="sources", id=callback_data.channel_id), state)
