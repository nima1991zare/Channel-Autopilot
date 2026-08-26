"""Shared FSM states and helpers for admin handlers."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class ChannelForm(StatesGroup):
    waiting_channel = State()
    waiting_tone = State()
    waiting_lang = State()
    waiting_schedule = State()
    waiting_quiet = State()
    waiting_cap = State()


class SourceForm(StatesGroup):
    waiting_url = State()
    waiting_interval = State()
    waiting_weight = State()
    waiting_filters = State()


class EditForm(StatesGroup):
    waiting_text = State()


class ComposeForm(StatesGroup):
    waiting_content = State()


def parse_schedule(raw: str) -> dict | None:
    """'interval 60'  →  {"mode":"interval","minutes":60}
    'fixed 09:00,18:30'  →  {"mode":"fixed","times":[...]}"""
    raw = raw.strip().lower()
    parts = raw.split(None, 1)
    if len(parts) != 2:
        return None
    mode, arg = parts
    if mode == "interval":
        try:
            minutes = int(arg)
        except ValueError:
            return None
        if minutes < 1:
            return None
        return {"mode": "interval", "minutes": minutes}
    if mode == "fixed":
        times = []
        for chunk in arg.replace(" ", "").split(","):
            if len(chunk) == 5 and chunk[2] == ":" and chunk.replace(":", "").isdigit():
                h, m = int(chunk[:2]), int(chunk[3:])
                if 0 <= h < 24 and 0 <= m < 60:
                    times.append(chunk)
                    continue
            return None
        return {"mode": "fixed", "times": times} if times else None
    return None


def parse_filters(raw: str) -> dict:
    """Format:  'include: automation, robotics\\nexclude: crypto'  — or '-' to clear."""
    filters = {"include": [], "exclude": []}
    if raw.strip() == "-":
        return filters
    for line in raw.splitlines():
        line = line.strip()
        for key in ("include", "exclude"):
            prefix = key + ":"
            if line.lower().startswith(prefix):
                words = [w.strip() for w in line[len(prefix):].split(",")]
                filters[key] = [w for w in words if w]
    return filters


def describe_schedule(schedule: dict) -> str:
    if (schedule or {}).get("mode") == "fixed":
        return "fixed @ " + ", ".join(schedule.get("times") or [])
    return f"every {(schedule or {}).get('minutes', 60)} min"
