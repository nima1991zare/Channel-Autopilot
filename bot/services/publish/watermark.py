"""PNG watermark overlay on outgoing images (Pillow).

The watermark file (WATERMARK_PATH, a transparent PNG) is pasted in the
bottom-right corner, scaled to ~18% of the image width. All Pillow work runs
in a thread — no blocking calls in the event loop.
"""

from __future__ import annotations

import asyncio
import io
from pathlib import Path

from loguru import logger
from PIL import Image

from bot.config import get_settings

MARGIN_RATIO = 0.03
WATERMARK_WIDTH_RATIO = 0.18
_wm_cache: Image.Image | None = None


def _load_watermark() -> Image.Image | None:
    global _wm_cache
    if _wm_cache is not None:
        return _wm_cache
    path = get_settings().watermark_path
    if not path or not Path(path).is_file():
        return None
    _wm_cache = Image.open(path).convert("RGBA")
    return _wm_cache


def _stamp(image_bytes: bytes) -> bytes:
    wm = _load_watermark()
    if wm is None:
        return image_bytes

    base = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
    target_w = max(32, int(base.width * WATERMARK_WIDTH_RATIO))
    ratio = target_w / wm.width
    wm_resized = wm.resize((target_w, max(1, int(wm.height * ratio))), Image.LANCZOS)

    margin = int(base.width * MARGIN_RATIO)
    pos = (base.width - wm_resized.width - margin, base.height - wm_resized.height - margin)
    base.alpha_composite(wm_resized, dest=pos)

    out = io.BytesIO()
    base.convert("RGB").save(out, format="JPEG", quality=88)
    return out.getvalue()


async def apply_watermark(image_bytes: bytes) -> bytes:
    """Return watermarked JPEG bytes; original bytes if no watermark configured."""
    try:
        return await asyncio.to_thread(_stamp, image_bytes)
    except Exception as exc:  # noqa: BLE001 — never lose a post over a watermark
        logger.warning("Watermarking failed, sending original image: {}", exc)
        return image_bytes
