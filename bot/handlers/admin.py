"""/admin dashboard: per-channel status, queue size, posts today, automation cost."""

from __future__ import annotations

import html

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import get_settings
from bot.db import session_scope
from bot.keyboards import NavCb, dashboard_kb
from bot.locales import t
from bot.models import AIUsage, Channel, Item, ItemStatus
from bot.models.base import utcnow

router = Router(name="admin")


async def _count(session: AsyncSession, channel_id: int, status: str, since=None) -> int:
    stmt = select(func.count(Item.id)).where(
        Item.channel_id == channel_id, Item.status == status
    )
    if since is not None:
        stmt = stmt.where(Item.published_at >= since)
    return (await session.scalar(stmt)) or 0


async def build_dashboard() -> str:
    settings = get_settings()
    day_start = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    lines = [t("dash.title")]
    if settings.dry_run:
        lines.append(t("dash.dry_run_on"))
    lines.append("")

    async with session_scope() as session:
        channels = (await session.execute(select(Channel))).scalars().all()
        if not channels:
            lines.append(t("dash.no_channels"))
        for ch in channels:
            queued = await _count(session, ch.id, ItemStatus.QUEUED)
            pending = await _count(session, ch.id, ItemStatus.PENDING_APPROVAL)
            today = await _count(session, ch.id, ItemStatus.PUBLISHED, since=day_start)
            state = "🟢" if ch.enabled else "⏸"
            lines.append(
                t(
                    "dash.channel_row",
                    state=state,
                    title=html.escape(ch.title),
                    mode=ch.mode,
                    queued=queued,
                    pending=pending,
                    today=today,
                    cap=ch.max_per_day,
                )
            )

        tokens_in, tokens_out = (
            await session.execute(
                select(
                    func.coalesce(func.sum(AIUsage.tokens_in), 0),
                    func.coalesce(func.sum(AIUsage.tokens_out), 0),
                ).where(AIUsage.created_at >= day_start)
            )
        ).one()

    cost = (
        tokens_in * settings.ai_cost_input_per_1m
        + tokens_out * settings.ai_cost_output_per_1m
    ) / 1_000_000
    lines.append("")
    lines.append(
        t("dash.ai_today", tokens_in=tokens_in, tokens_out=tokens_out, cost=f"{cost:.4f}")
    )
    return "\n".join(lines)


@router.message(Command("start", "admin"))
async def cmd_admin(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(await build_dashboard(), reply_markup=dashboard_kb())


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(t("common.cancelled"), reply_markup=dashboard_kb())


@router.callback_query(NavCb.filter(F.to == "dash"))
async def nav_dash(cq: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    try:
        await cq.message.edit_text(await build_dashboard(), reply_markup=dashboard_kb())
    except Exception:  # noqa: BLE001 — "message is not modified" and similar
        pass
    await cq.answer()
