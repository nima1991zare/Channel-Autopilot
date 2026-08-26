"""Inline keyboard builders. All labels come from the locale module."""

from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from bot.keyboards.callbacks import (
    AppCb,
    ChanCb,
    ComposeCb,
    NavCb,
    PipeCb,
    SrcCb,
    StatsCb,
)
from bot.locales import t
from bot.models import Channel, ChannelMode, Source, SourceType


def _on(flag: bool) -> str:
    return "✅" if flag else "☑️"


def dashboard_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t("kb.channels"), callback_data=NavCb(to="channels"))
    b.button(text=t("kb.queue"), callback_data=NavCb(to="queue"))
    b.button(text=t("kb.compose"), callback_data=ComposeCb(action="start"))
    b.button(text=t("kb.stats"), callback_data=NavCb(to="stats"))
    b.button(text=t("kb.refresh"), callback_data=NavCb(to="dash"))
    b.adjust(2, 2, 1)
    return b.as_markup()


def back_kb(to: str = "dash", arg: int = 0) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t("kb.back"), callback_data=NavCb(to=to, arg=arg))
    return b.as_markup()


# ── channels ─────────────────────────────────────────────────────────────────


def channels_list_kb(channels: list[Channel]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for ch in channels:
        status = "🟢" if ch.enabled else "⏸"
        b.button(
            text=f"{status} {ch.title} ({ch.mode})",
            callback_data=ChanCb(action="open", id=ch.id),
        )
    b.button(text=t("kb.add_channel"), callback_data=ChanCb(action="add"))
    b.button(text=t("kb.back"), callback_data=NavCb(to="dash"))
    b.adjust(1)
    return b.as_markup()


def channel_menu_kb(ch: Channel) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    mode_label = t("kb.mode_auto") if ch.mode == ChannelMode.AUTO else t("kb.mode_approval")
    b.button(text=mode_label, callback_data=ChanCb(action="mode", id=ch.id))
    b.button(
        text=t("kb.enabled") if ch.enabled else t("kb.disabled"),
        callback_data=ChanCb(action="toggle", id=ch.id),
    )
    b.button(text=t("kb.tone"), callback_data=ChanCb(action="tone", id=ch.id))
    b.button(text=t("kb.lang", lang=ch.target_lang), callback_data=ChanCb(action="lang", id=ch.id))
    b.button(text=t("kb.schedule"), callback_data=ChanCb(action="schedule", id=ch.id))
    b.button(text=t("kb.quiet"), callback_data=ChanCb(action="quiet", id=ch.id))
    b.button(text=t("kb.cap", cap=ch.max_per_day), callback_data=ChanCb(action="cap", id=ch.id))
    b.button(
        text=t("kb.watermark", state=_on(ch.watermark_enabled)),
        callback_data=ChanCb(action="wm", id=ch.id),
    )
    b.button(text=t("kb.pipeline"), callback_data=ChanCb(action="pipeline", id=ch.id))
    b.button(text=t("kb.sources"), callback_data=ChanCb(action="sources", id=ch.id))
    b.button(text=t("kb.delete"), callback_data=ChanCb(action="delete", id=ch.id))
    b.button(text=t("kb.back"), callback_data=NavCb(to="channels"))
    b.adjust(2, 2, 2, 2, 2, 1)
    return b.as_markup()


def pipeline_kb(ch: Channel) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    steps = [
        ("summarize", t("kb.pipe_summarize")),
        ("rewrite", t("kb.pipe_rewrite")),
        ("translate", t("kb.pipe_translate")),
        ("emoji", t("kb.pipe_emoji")),
        ("attribution", t("kb.pipe_attribution")),
    ]
    for step, label in steps:
        b.button(
            text=f"{_on(bool(ch.pipe(step)))} {label}",
            callback_data=PipeCb(channel_id=ch.id, step=step),
        )
    b.button(
        text=t("kb.pipe_hashtags", n=ch.pipe("hashtags", 0)),
        callback_data=PipeCb(channel_id=ch.id, step="hashtags"),
    )
    b.button(
        text=t("kb.pipe_summary_len", n=ch.pipe("summary_len", 400)),
        callback_data=PipeCb(channel_id=ch.id, step="summary_len"),
    )
    b.button(text=t("kb.back"), callback_data=ChanCb(action="open", id=ch.id))
    b.adjust(1)
    return b.as_markup()


def confirm_delete_kb(kind: str, id_: int, channel_id: int = 0) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if kind == "channel":
        b.button(text=t("kb.confirm_delete"), callback_data=ChanCb(action="delete_yes", id=id_))
        b.button(text=t("kb.cancel"), callback_data=ChanCb(action="open", id=id_))
    else:
        b.button(
            text=t("kb.confirm_delete"),
            callback_data=SrcCb(action="delete_yes", id=id_, channel_id=channel_id),
        )
        b.button(text=t("kb.cancel"), callback_data=SrcCb(action="open", id=id_, channel_id=channel_id))
    b.adjust(2)
    return b.as_markup()


# ── sources ──────────────────────────────────────────────────────────────────


def sources_list_kb(channel_id: int, sources: list[Source]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    icons = {SourceType.RSS: "📰", SourceType.TELEGRAM: "📣", SourceType.YOUTUBE: "▶️"}
    for s in sources:
        status = "🟢" if s.enabled else "⏸"
        b.button(
            text=f"{status} {icons.get(s.type, '❔')} {s.display_name}",
            callback_data=SrcCb(action="open", id=s.id, channel_id=channel_id),
        )
    b.button(text=t("kb.add_source"), callback_data=SrcCb(action="add", channel_id=channel_id))
    b.button(text=t("kb.back"), callback_data=ChanCb(action="open", id=channel_id))
    b.adjust(1)
    return b.as_markup()


def source_type_kb(channel_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for stype in SourceType.ALL:
        b.button(
            text=t(f"kb.src_type_{stype}"),
            callback_data=SrcCb(action="type", channel_id=channel_id, extra=stype),
        )
    b.button(text=t("kb.cancel"), callback_data=ChanCb(action="sources", id=channel_id))
    b.adjust(3, 1)
    return b.as_markup()


def source_menu_kb(s: Source) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(
        text=t("kb.src_pause") if s.enabled else t("kb.src_resume"),
        callback_data=SrcCb(action="toggle", id=s.id, channel_id=s.channel_id),
    )
    b.button(
        text=t("kb.src_test"),
        callback_data=SrcCb(action="test", id=s.id, channel_id=s.channel_id),
    )
    b.button(
        text=t("kb.src_interval", n=s.interval_minutes),
        callback_data=SrcCb(action="interval", id=s.id, channel_id=s.channel_id),
    )
    b.button(
        text=t("kb.src_weight", n=s.weight),
        callback_data=SrcCb(action="weight", id=s.id, channel_id=s.channel_id),
    )
    b.button(
        text=t("kb.src_filters"),
        callback_data=SrcCb(action="filters", id=s.id, channel_id=s.channel_id),
    )
    b.button(
        text=t("kb.delete"),
        callback_data=SrcCb(action="delete", id=s.id, channel_id=s.channel_id),
    )
    b.button(text=t("kb.back"), callback_data=ChanCb(action="sources", id=s.channel_id))
    b.adjust(2, 2, 2, 1)
    return b.as_markup()


# ── approval / queue ─────────────────────────────────────────────────────────


def approval_kb(item_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t("kb.approve"), callback_data=AppCb(action="publish", item_id=item_id))
    b.button(text=t("kb.edit"), callback_data=AppCb(action="edit", item_id=item_id))
    b.button(text=t("kb.reject"), callback_data=AppCb(action="reject", item_id=item_id))
    b.adjust(3)
    return b.as_markup()


def queue_kb(channel_ids_with_queued: list[tuple[int, str, int]]) -> InlineKeyboardMarkup:
    """[(channel_id, title, queued_count)] → 'send next draft' buttons."""
    b = InlineKeyboardBuilder()
    for ch_id, title, count in channel_ids_with_queued:
        if count:
            b.button(
                text=t("kb.queue_next", title=title, count=count),
                callback_data=AppCb(action="next", item_id=ch_id),
            )
    b.button(text=t("kb.back"), callback_data=NavCb(to="dash"))
    b.adjust(1)
    return b.as_markup()


# ── compose / stats ──────────────────────────────────────────────────────────


def compose_channels_kb(channels: list[Channel]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for ch in channels:
        b.button(text=ch.title, callback_data=ComposeCb(action="pick", channel_id=ch.id))
    b.button(text=t("kb.cancel"), callback_data=ComposeCb(action="cancel"))
    b.adjust(1)
    return b.as_markup()


def compose_confirm_kb(channel_id: int) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t("kb.post_now"), callback_data=ComposeCb(action="confirm", channel_id=channel_id))
    b.button(text=t("kb.cancel"), callback_data=ComposeCb(action="cancel"))
    b.adjust(2)
    return b.as_markup()


def stats_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=t("kb.stats_7d"), callback_data=StatsCb(days=7))
    b.button(text=t("kb.stats_30d"), callback_data=StatsCb(days=30))
    b.button(text=t("kb.back"), callback_data=NavCb(to="dash"))
    b.adjust(2, 1)
    return b.as_markup()
