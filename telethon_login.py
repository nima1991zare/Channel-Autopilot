"""One-time interactive Telethon login.

Run this ONCE on the host (or `docker compose run --rm bot python telethon_login.py`)
to create the userbot session file used for scraping public channels:

    python telethon_login.py

You'll be asked for the phone number, the login code Telegram sends you, and
your 2FA password if set. The session is stored at data/<SESSION_NAME>.session.

⚠️ Use a spare/secondary account — see the README's responsible-use notes.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from telethon import TelegramClient

from bot.config import get_settings


async def main() -> None:
    settings = get_settings()
    if not settings.telethon_enabled:
        raise SystemExit(
            "Set TELETHON_API_ID and TELETHON_API_HASH in .env first "
            "(get them at https://my.telegram.org)."
        )
    Path("data").mkdir(exist_ok=True)
    session_path = str(Path("data") / settings.telethon_session_name)
    client = TelegramClient(session_path, settings.telethon_api_id, settings.telethon_api_hash)
    await client.start()  # interactive: phone → code → (2FA)
    me = await client.get_me()
    print(f"✅ Logged in as {me.first_name} (@{me.username or '—'}).")
    print(f"Session saved to {session_path}.session — the bot can now scrape public channels.")
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
