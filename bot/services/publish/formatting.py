"""Telegram-HTML post assembly and length handling.

Telegram limits: 4096 chars for messages, 1024 for media captions.
Long texts are split on paragraph boundaries; captions are trimmed gracefully
(the attribution line is always preserved).
"""

from __future__ import annotations

import html
import re

from bot.locales import t

TEXT_LIMIT = 4096
CAPTION_LIMIT = 1024

_RLM = "\u200f"  # right-to-left mark, keeps mixed RTL/LTR lines tidy


def _is_rtl(text: str) -> bool:
    rtl_chars = len(re.findall(r"[\u0590-\u08FF]", text))
    return rtl_chars > max(10, len(text) * 0.3)


def format_post(
    text: str,
    hashtags: list[str],
    url: str | None,
    source_title: str | None,
    attribution: bool = True,
    ai_failed: bool = False,
) -> str:
    """Assemble the final HTML post body from plain-text automation output."""
    body = html.escape(text.strip(), quote=False)

    if _is_rtl(text):
        # prefix each line with RLM so links/numbers don't flip the direction
        body = "\n".join(f"{_RLM}{line}" if line.strip() else line for line in body.splitlines())

    parts: list[str] = []
    if ai_failed:
        parts.append(f"<i>{html.escape(t('item.ai_failed_note'))}</i>")
    parts.append(body)

    if hashtags:
        parts.append(" ".join(html.escape(h) for h in hashtags))

    if attribution and url:
        label = html.escape(source_title or t("post.source"))
        parts.append(f'🔗 <a href="{html.escape(url, quote=True)}">{label}</a>')

    return "\n\n".join(p for p in parts if p.strip())


def _hard_trim_html(text: str, limit: int) -> str:
    """Trim without cutting an HTML tag or entity in half."""
    if len(text) <= limit:
        return text
    cut = text[:limit - 1]
    # don't stop inside a tag
    lt, gt = cut.rfind("<"), cut.rfind(">")
    if lt > gt:
        cut = cut[:lt]
    # don't stop inside an entity like &amp;
    amp, semi = cut.rfind("&"), cut.rfind(";")
    if amp > semi:
        cut = cut[:amp]
    space = cut.rfind(" ")
    if space > limit * 0.5:
        cut = cut[:space]
    return cut.rstrip() + "…"


def split_for_telegram(text: str, limit: int = TEXT_LIMIT) -> list[str]:
    """Split HTML text into <=limit chunks on paragraph/line boundaries."""
    if len(text) <= limit:
        return [text]
    chunks: list[str] = []
    current = ""
    for para in text.split("\n\n"):
        candidate = f"{current}\n\n{para}" if current else para
        if len(candidate) <= limit:
            current = candidate
            continue
        if current:
            chunks.append(current)
            current = ""
        if len(para) <= limit:
            current = para
        else:  # single huge paragraph — split by lines, then hard-trim
            for line in para.split("\n"):
                candidate = f"{current}\n{line}" if current else line
                if len(candidate) <= limit:
                    current = candidate
                else:
                    if current:
                        chunks.append(current)
                    current = _hard_trim_html(line, limit) if len(line) > limit else line
    if current:
        chunks.append(current)
    return chunks


def trim_caption(text: str, limit: int = CAPTION_LIMIT) -> str:
    """Trim a caption but keep the trailing attribution link if present."""
    if len(text) <= limit:
        return text
    paragraphs = text.split("\n\n")
    tail = ""
    if paragraphs and "<a href=" in paragraphs[-1]:
        tail = "\n\n" + paragraphs[-1]
        text = "\n\n".join(paragraphs[:-1])
    return _hard_trim_html(text, limit - len(tail)) + tail
