"""Content source attached to a target channel."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from bot.models.base import Base, utcnow

if TYPE_CHECKING:
    from bot.models.channel import Channel


class SourceType:
    RSS = "rss"
    TELEGRAM = "telegram"
    YOUTUBE = "youtube"

    ALL = (RSS, TELEGRAM, YOUTUBE)


def default_filters() -> dict[str, Any]:
    return {"include": [], "exclude": []}


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    channel_id: Mapped[int] = mapped_column(
        ForeignKey("channels.id", ondelete="CASCADE"), index=True
    )
    type: Mapped[str] = mapped_column(String(16))  # rss / telegram / youtube
    url_or_handle: Mapped[str] = mapped_column(String(1024))
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    interval_minutes: Mapped[int] = mapped_column(Integer, default=10)
    filters: Mapped[dict[str, Any]] = mapped_column(JSON, default=default_filters)
    weight: Mapped[int] = mapped_column(Integer, default=1)  # publish priority boost
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    # Opaque per-source cursor: last telegram msg id / RSS etag, etc.
    cursor: Mapped[str | None] = mapped_column(String(255), nullable=True)
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    channel: Mapped["Channel"] = relationship(back_populates="sources", lazy="joined")

    @property
    def display_name(self) -> str:
        return self.title or self.url_or_handle[:48]

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Source {self.id} {self.type} {self.url_or_handle!r}>"
