"""Deduplication.

Layer 1 (exact):  SHA-256 of normalized text + URL — enforced by the DB unique
                  constraint on items.content_hash; the ingest job treats an
                  IntegrityError as "already seen".

Layer 2 (fuzzy):  embedding cosine similarity against the last N items of the
                  same channel (threshold configurable, default 0.88).
                  If the embeddings API is unavailable (or EMBEDDING_MODEL is
                  empty), falls back to trigram (3-gram) Jaccard similarity on
                  normalized text.

Same story from multiple sources therefore publishes only once per channel.
"""

from __future__ import annotations

import math
from array import array
from datetime import datetime
from typing import Sequence

from loguru import logger
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.config import get_settings
from bot.models import Item, ItemStatus
from bot.utils import normalize_text

# ── embedding blob helpers (no numpy needed) ────────────────────────────────


def encode_embedding(vec: Sequence[float]) -> bytes:
    return array("f", vec).tobytes()


def decode_embedding(blob: bytes) -> list[float]:
    a = array("f")
    a.frombytes(blob)
    return list(a)


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


# ── trigram fallback ─────────────────────────────────────────────────────────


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
    embedding: list[float] | None,
    exclude_item_id: int | None = None,
) -> tuple[int, float] | None:
    """Return (existing_item_id, similarity) if `text` duplicates a recent item.

    Compares against the last DEDUP_WINDOW items of this channel that are not
    already dropped (i.e. everything that was queued/published/pending).
    """
    settings = get_settings()
    stmt = (
        select(Item.id, Item.embedding, Item.orig_text)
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

    # Preferred: embedding cosine similarity
    if embedding is not None:
        best: tuple[int, float] | None = None
        for item_id, blob, _orig in rows:
            if blob is None:
                continue
            sim = cosine_similarity(embedding, decode_embedding(blob))
            if best is None or sim > best[1]:
                best = (item_id, sim)
        if best is not None and best[1] >= settings.dedup_threshold:
            logger.info(
                "Fuzzy dup (embeddings): item {} sim={:.3f} ({} candidates, {:.0f}ms)",
                best[0],
                best[1],
                len(rows),
                (datetime.now() - started).total_seconds() * 1000,
            )
            return best
        return None

    # Fallback: trigram similarity
    best = None
    for item_id, _blob, orig in rows:
        sim = trigram_similarity(text, orig or "")
        if best is None or sim > best[1]:
            best = (item_id, sim)
    if best is not None and best[1] >= settings.trigram_threshold:
        logger.info("Fuzzy dup (trigram): item {} sim={:.3f}", best[0], best[1])
        return best
    return None
