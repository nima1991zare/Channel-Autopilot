"""CallbackData factories for all inline keyboards."""

from __future__ import annotations

from aiogram.filters.callback_data import CallbackData


class NavCb(CallbackData, prefix="nav"):
    """Top-level navigation: dash / channels / queue / stats."""

    to: str
    arg: int = 0


class ChanCb(CallbackData, prefix="ch"):
    """Channel actions: open/mode/tone/lang/schedule/quiet/cap/wm/toggle/
    pipeline/sources/delete/delete_yes/add."""

    action: str
    id: int = 0


class PipeCb(CallbackData, prefix="pipe"):
    """Pipeline step toggles for a channel."""

    channel_id: int
    step: str  # summarize/rewrite/translate/emoji/attribution/hashtags/summary_len


class SrcCb(CallbackData, prefix="src"):
    """Source actions: open/toggle/interval/filters/weight/test/delete/
    delete_yes/add/type."""

    action: str
    id: int = 0
    channel_id: int = 0
    extra: str = ""


class AppCb(CallbackData, prefix="app"):
    """Approval queue: publish/edit/reject + queue browsing (next)."""

    action: str
    item_id: int


class ComposeCb(CallbackData, prefix="comp"):
    """Manual composer: pick / confirm / cancel."""

    action: str
    channel_id: int = 0


class StatsCb(CallbackData, prefix="stats"):
    days: int
