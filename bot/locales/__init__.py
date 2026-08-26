"""All user-facing strings. Language selected via DEFAULT_LANG (en / fa)."""

from __future__ import annotations

from loguru import logger

from bot.config import get_settings
from bot.locales.en import STRINGS as EN
from bot.locales.fa import STRINGS as FA

_LOCALES: dict[str, dict[str, str]] = {"en": EN, "fa": FA}


def t(key: str, **kwargs: object) -> str:
    """Translate `key` in the configured language, falling back to English."""
    lang = get_settings().default_lang.lower()
    table = _LOCALES.get(lang, EN)
    template = table.get(key) or EN.get(key)
    if template is None:
        logger.warning("Missing locale key: {}", key)
        return key
    try:
        return template.format(**kwargs)
    except (KeyError, IndexError) as exc:
        logger.warning("Locale format error for {}: {}", key, exc)
        return template
