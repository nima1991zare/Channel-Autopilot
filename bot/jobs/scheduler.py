"""APScheduler wiring. All ticks are singletons (max_instances=1, coalesce)."""

from __future__ import annotations

from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from bot.jobs.cleanup import cleanup_tick
from bot.jobs.fetch import fetch_tick
from bot.jobs.process import process_tick
from bot.jobs.publish import publish_tick

_DEFAULTS = {
    "coalesce": True,
    "max_instances": 1,
    "misfire_grace_time": 30,
}


def build_scheduler(bot: Bot) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(job_defaults=_DEFAULTS)
    scheduler.add_job(fetch_tick, "interval", seconds=60, args=[bot], id="fetch_tick")
    scheduler.add_job(process_tick, "interval", seconds=45, args=[bot], id="process_tick")
    scheduler.add_job(publish_tick, "interval", seconds=30, args=[bot], id="publish_tick")
    scheduler.add_job(
        cleanup_tick, "interval", minutes=30, args=[bot], id="cleanup_tick",
        misfire_grace_time=300,
    )
    return scheduler
