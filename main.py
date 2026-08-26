"""automation Channel Autopilot — entrypoint.

Starts the aiogram bot (admin UI + publishing) and the APScheduler jobs
(fetch → process → publish → cleanup). The Telethon scraper connects lazily
on the first telegram-source fetch and is fully isolated from the bot.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand
from loguru import logger

from bot.config import get_settings, setup_logging
from bot.db import dispose_db, init_db
from bot.handlers import build_root_router
from bot.jobs import build_scheduler
from bot.middlewares import AdminOnlyMiddleware
from bot.notify import notify_admins
from bot.services.ingest import get_scraper


async def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    Path(settings.media_dir).mkdir(parents=True, exist_ok=True)

    if not settings.admin_ids:
        raise SystemExit("ADMIN_IDS is empty — set at least one admin Telegram user id.")

    await init_db()

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.message.outer_middleware(AdminOnlyMiddleware())
    dp.callback_query.outer_middleware(AdminOnlyMiddleware())
    dp.include_router(build_root_router())

    await bot.set_my_commands(
        [
            BotCommand(command="admin", description="Dashboard"),
            BotCommand(command="cancel", description="Cancel current action"),
        ]
    )

    scheduler = build_scheduler(bot)
    scheduler.start()

    me = await bot.me()
    logger.info(
        "Started @{} | dry_run={} | admins={} | telethon={}",
        me.username, settings.dry_run, settings.admin_ids, settings.telethon_enabled,
    )
    if settings.dry_run:
        await notify_admins(bot, "🧪 Bot started in DRY RUN mode — nothing will be published.")

    try:
        await dp.start_polling(bot, allowed_updates=["message", "callback_query"])
    finally:
        scheduler.shutdown(wait=False)
        await get_scraper().close()
        await bot.session.close()
        await dispose_db()
        logger.info("Shutdown complete")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
