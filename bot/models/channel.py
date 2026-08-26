"""Target Telegram channel configuration."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bot.models.base import Base, utcnow

if TYPE_CHECKING:
    from bot.models.source import Source


class ChannelMode:
    AUTO = "auto"
    APPROVAL = "approval"


def default_schedule() -> dict[str, Any]:
    """Either {"mode": "interval", "minutes": 60}
    or     {"mode": "fixed", "times": ["09:00", "13:00", "19:00"]}."""
    return {"mode": "interval", "minutes": 60}


def default_pipeline() -> dict[str, Any]:
    """Per-channel automation pipeline switches."""
    return {
        "summarize": True,
        "summary_len": 400,   # target character length of the summary
        "rewrite": True,
        "translate": False,
        "hashtags": 3,        # 0 disables hashtag suggestion
        "emoji": False,
        "attribution": True,  # source credit line, ON by default
    }


class Channel(Base):
    __tablename__ = "channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tg_channel_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(255))
    mode: Mapped[str] = mapped_column(String(16), default=ChannelMode.APPROVAL)
    tone_prompt: Mapped[str | None] = mapped_column(Text, nullable=True)
    target_lang: Mapped[str] = mapped_column(String(8), default="en")
    schedule: Mapped[dict[str, Any]] = mapped_column(JSON, default=default_schedule)
    pipeline: Mapped[dict[str, Any]] = mapped_column(JSON, default=default_pipeline)
    max_per_day: Mapped[int] = mapped_column(Integer, default=20)
    quiet_hours: Mapped[str | None] = mapped_column(String(16), nullable=True)  # "00:00-08:00"
    watermark_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_slot_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    sources: Mapped[list["Source"]] = relationship(
        back_populates="channel", cascade="all, delete-orphan", lazy="selectin"
    )

    def pipe(self, key: str, default: Any = None) -> Any:
        base = default_pipeline()
        base.update(self.pipeline or {})
        return base.get(key, default)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Channel {self.id} {self.title!r} mode={self.mode}>"
