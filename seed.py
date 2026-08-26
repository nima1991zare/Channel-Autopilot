"""Seed script: one demo channel + two sample RSS sources.

Usage:
    python seed.py --channel-id -1001234567890 --title "My Tech Channel"

If --channel-id is omitted, a placeholder id is used; edit it later from the
admin bot (or re-run seed with the real id). Running twice is safe.
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from sqlalchemy import select

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # Windows consoles

from bot.config import get_settings, setup_logging
from bot.db import init_db, session_scope
from bot.models import Channel, ChannelMode, Source, SourceType, default_pipeline

SAMPLE_SOURCES = [
    ("The Verge", "https://www.theverge.com/rss/index.xml"),
    ("Hacker News frontpage", "https://hnrss.org/frontpage"),
]


async def seed(tg_channel_id: int, title: str) -> None:
    await init_db()
    async with session_scope() as session:
        channel = await session.scalar(
            select(Channel).where(Channel.tg_channel_id == tg_channel_id)
        )
        if channel is None:
            channel = Channel(
                tg_channel_id=tg_channel_id,
                title=title,
                mode=ChannelMode.APPROVAL,  # safe default: admin approves drafts
                tone_prompt="Casual tech news voice. Short punchy sentences. No hype.",
                target_lang=get_settings().default_lang,
                schedule={"mode": "interval", "minutes": 90},
                pipeline=default_pipeline(),
                max_per_day=10,
                quiet_hours="00:00-08:00",
            )
            session.add(channel)
            await session.flush()
            print(f"✅ Created channel '{title}' (tg id {tg_channel_id})")
        else:
            print(f"ℹ️ Channel already exists: '{channel.title}'")

        for src_title, url in SAMPLE_SOURCES:
            exists = await session.scalar(
                select(Source).where(
                    Source.channel_id == channel.id, Source.url_or_handle == url
                )
            )
            if exists:
                print(f"ℹ️ Source already exists: {src_title}")
                continue
            session.add(
                Source(
                    channel_id=channel.id,
                    type=SourceType.RSS,
                    url_or_handle=url,
                    title=src_title,
                    interval_minutes=10,
                    weight=1,
                )
            )
            print(f"✅ Added RSS source: {src_title}")

    print("\nDone. Start the bot with `python main.py` and open /admin.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--channel-id",
        type=int,
        default=-1001111111111,
        help="Telegram channel id (bot must be admin there), e.g. -1001234567890",
    )
    parser.add_argument("--title", default="Demo Tech Channel")
    args = parser.parse_args()

    setup_logging("INFO")
    asyncio.run(seed(args.channel_id, args.title))
