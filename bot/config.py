"""Application configuration loaded from environment / .env file."""

from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from loguru import logger
from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Telegram bot
    bot_token: str
    # NoDecode: we parse "111,222" ourselves instead of requiring JSON
    admin_ids: Annotated[list[int], NoDecode] = []

    # automation provider (provider-compatible)
    ai_base_url: str = "https://api.provider.com/v1"
    ai_api_key: str = ""
    ai_model: str = "model-mini"
    embedding_model: str = ""
    ai_cost_input_per_1m: float = 0.0
    ai_cost_output_per_1m: float = 0.0

    # Telethon userbot (optional)
    telethon_api_id: int | None = None
    telethon_api_hash: str | None = None
    telethon_session_name: str = "userbot"

    # Storage
    db_url: str = "sqlite+aiosqlite:///data/bot.db"
    media_dir: str = "data/media"

    # Behaviour
    default_lang: str = "en"
    dry_run: bool = False
    watermark_path: str = ""
    dedup_threshold: float = 0.88
    trigram_threshold: float = 0.55
    dedup_window: int = 500
    max_media_mb: int = 20

    log_level: str = "INFO"

    @field_validator("admin_ids", mode="before")
    @classmethod
    def _parse_admin_ids(cls, v: object) -> object:
        if isinstance(v, int):
            return [v]
        if isinstance(v, str):
            return [int(x) for x in v.replace(";", ",").split(",") if x.strip()]
        return v

    @field_validator("telethon_api_id", mode="before")
    @classmethod
    def _empty_to_none(cls, v: object) -> object:
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @property
    def telethon_enabled(self) -> bool:
        return bool(self.telethon_api_id and self.telethon_api_hash)

    @property
    def embeddings_enabled(self) -> bool:
        return bool(self.embedding_model)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


def setup_logging(level: str = "INFO") -> None:
    """Configure loguru: pretty console sink + rotating file sink."""
    logger.remove()
    logger.add(
        sys.stderr,
        level=level.upper(),
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>"
        ),
    )
    log_dir = Path("data/logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    logger.add(
        log_dir / "bot.log",
        level=level.upper(),
        rotation="10 MB",
        retention="14 days",
        enqueue=True,
    )
