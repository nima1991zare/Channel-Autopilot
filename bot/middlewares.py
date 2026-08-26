"""Admin-only access: silently drop updates from anyone not in ADMIN_IDS."""

from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject
from loguru import logger

from bot.config import get_settings


class AdminOnlyMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = None
        if isinstance(event, (Message, CallbackQuery)):
            user = event.from_user
        if user is None or user.id not in get_settings().admin_ids:
            if user is not None:
                logger.debug("Dropped update from non-admin {}", user.id)
            if isinstance(event, CallbackQuery):
                await event.answer()  # dismiss the loading spinner
            return None
        return await handler(event, data)
