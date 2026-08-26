from aiogram import Router

from bot.handlers.admin import router as admin_router
from bot.handlers.channels import router as channels_router
from bot.handlers.sources import router as sources_router
from bot.handlers.approval import router as approval_router
from bot.handlers.compose import router as compose_router
from bot.handlers.stats import router as stats_router


def build_root_router() -> Router:
    root = Router(name="root")
    root.include_router(admin_router)
    root.include_router(channels_router)
    root.include_router(sources_router)
    root.include_router(approval_router)
    root.include_router(compose_router)
    root.include_router(stats_router)
    return root
