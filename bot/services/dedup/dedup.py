"""Deduplication.

Layer 1 (exact):  SHA-256 of normalized text + URL — enforced by the DB unique
                  constraint on items.content_hash; the ingest job treats an
                  IntegrityError as "already seen".

Layer 2 (fuzzy):  trigram (3-gram) Jaccard similarity against the last N items
                  of the same channel.

Same story from multiple sources therefore publishes only once per channel.
"""

from __future__ import annotations

from datetime import datetime

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import get_settings
from bot.models import Item, ItemStatus
from bot.utils import normalize_text

# ── trigram similarity ───────────────────────────────────────────────────────


def _trigrams(text: str) -> set[str]:
    text = normalize_text(text)
    padded = f"  {text} "
    return {padded[i : i + 3] for i in range(len(padded) - 2)}


def trigram_similarity(a: str, b: str) -> float:
    ta, tb = _trigrams(a), _trigrams(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


# ── fuzzy duplicate lookup ───────────────────────────────────────────────────


async def find_fuzzy_duplicate(
    session: AsyncSession,
    channel_id: int,
    text: str,
    exclude_item_id: int | None = None,
) -> tuple[int, float] | None:
    """Return (existing_item_id, similarity) if `text` duplicates a recent item.

    Compares against the last DEDUP_WINDOW items of this channel that are not
    already dropped (i.e. everything that was queued/published/pending).
    """
    settings = get_settings()
    stmt = (
        select(Item.id, Item.orig_text)
        .where(
            Item.channel_id == channel_id,
            Item.status.in_(
                [
                    ItemStatus.QUEUED,
                    ItemStatus.PENDING_APPROVAL,
                    ItemStatus.PUBLISHING,
                    ItemStatus.PUBLISHED,
                ]
            ),
        )
        .order_by(Item.created_at.desc())
        .limit(settings.dedup_window)
    )
    if exclude_item_id is not None:
        stmt = stmt.where(Item.id != exclude_item_id)

    rows = (await session.execute(stmt)).all()
    if not rows:
        return None

    started = datetime.now()

    best: tuple[int, float] | None = None
    for item_id, orig in rows:
        sim = trigram_similarity(text, orig or "")
        if best is None or sim > best[1]:
            best = (item_id, sim)
    if best is not None and best[1] >= settings.trigram_threshold:
        logger.info(
            "Fuzzy dup (trigram): item {} sim={:.3f} ({} candidates, {:.0f}ms)",
            best[0],
            best[1],
            len(rows),
            (datetime.now() - started).total_seconds() * 1000,
        )
        return best
    return None
