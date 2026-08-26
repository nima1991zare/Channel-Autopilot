"""A single piece of content flowing through the pipeline."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from bot.models.base import Base, utcnow


class ItemStatus:
    NEW = "new"                            # ingested, not yet processed
    DUPLICATE = "duplicate"                # dropped by fuzzy dedup
    PROCESSED = "processed"                # automation done (transient, see QUEUED)
    QUEUED = "queued"                      # ready to publish
    PUBLISHING = "publishing"              # claimed by a publish worker (lock)
    PENDING_APPROVAL = "pending_approval"  # draft sent to admins
    PUBLISHED = "published"
    REJECTED = "rejected"
    FAILED = "failed"


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int | None] = mapped_column(
        ForeignKey("sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    channel_id: Mapped[int] = mapped_column(
        ForeignKey("channels.id", ondelete="CASCADE"), index=True
    )
    orig_text: Mapped[str] = mapped_column(Text)
    # {"photos": ["url or local path", ...], "video": "url or local path" | null}
    orig_media: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    embedding: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default=ItemStatus.NEW, index=True)
    processed_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_failed: Mapped[bool] = mapped_column(Boolean, default=False)
    error: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    pending_since: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # message ids of admin preview messages: {"<admin_id>": <message_id>}
    approval_msgs: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    published_msg_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Item {self.id} ch={self.channel_id} status={self.status}>"
