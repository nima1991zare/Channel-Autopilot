"""Stats: posts per source, dedup hits, automation token spend (7/30 days)."""

from __future__ import annotations

import html
from datetime import timedelta

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery
from sqlalchemy import func, select

from bot.config import get_settings
from bot.db import session_scope
from bot.keyboards import NavCb, StatsCb, stats_kb
from bot.locales import t
from bot.models import AIUsage, Item, ItemStatus, Source
from bot.models.base import utcnow

router = Router(name="stats")


async def build_stats(days: int) -> str:
    settings = get_settings()
    since = utcnow() - timedelta(days=days)
    lines = [t("stats.title", days=days), ""]

    async with session_scope() as session:
        # posts per source
        rows = (
            await session.execute(
                select(
                    func.coalesce(Source.title, Source.url_or_handle, "manual"),
                    func.count(Item.id),
                )
                .select_from(Item)
                .outerjoin(Source, Item.source_id == Source.id)
                .where(Item.status == ItemStatus.PUBLISHED, Item.published_at >= since)
                .group_by(Source.id)
                .order_by(func.count(Item.id).desc())
            )
        ).all()
        lines.append(t("stats.posts_header"))
        if rows:
            for name, count in rows[:15]:
                lines.append(f"  • {html.escape(str(name)[:40])}: <b>{count}</b>")
        else:
            lines.append("  —")

        # dedup hits
        dup_exact_window = (
            await session.scalar(
                select(func.count(Item.id)).where(
                    Item.status == ItemStatus.DUPLICATE, Item.created_at >= since
                )
            )
        ) or 0
        lines.append("")
        lines.append(t("stats.dedup", count=dup_exact_window))

        # automation token spend
        tokens_in, tokens_out = (
            await session.execute(
                select(
                    func.coalesce(func.sum(AIUsage.tokens_in), 0),
                    func.coalesce(func.sum(AIUsage.tokens_out), 0),
                ).where(AIUsage.created_at >= since)
            )
        ).one()

    cost = (
        tokens_in * settings.ai_cost_input_per_1m
        + tokens_out * settings.ai_cost_output_per_1m
    ) / 1_000_000
    lines.append(
        t("stats.automation", tokens_in=tokens_in, tokens_out=tokens_out, cost=f"{cost:.4f}")
    )
    return "\n".join(lines)


@router.callback_query(NavCb.filter(F.to == "stats"))
async def stats_default(cq: CallbackQuery) -> None:
    try:
        await cq.message.edit_text(await build_stats(7), reply_markup=stats_kb())
    except TelegramBadRequest:
        pass
    await cq.answer()


@router.callback_query(StatsCb.filter())
async def stats_period(cq: CallbackQuery, callback_data: StatsCb) -> None:
    try:
        await cq.message.edit_text(
            await build_stats(callback_data.days), reply_markup=stats_kb()
        )
    except TelegramBadRequest:
        pass
    await cq.answer()
