# Telegram Channel Relay

Collect posts from public Telegram channels, RSS feeds, and YouTube feeds;
deduplicate them; and publish them to Telegram channels on a schedule. Content
processing is deterministic: source text is preserved, escaped for Telegram
HTML, and accompanied by a source link when one is available.

Publishing can be automatic or require an administrator to approve or edit each
draft. All channel, source, queue, schedule, and statistics management happens
inside Telegram.

## Architecture

```text
sources -> exact hash dedup -> trigram similarity -> Telegram formatting -> queue
                                                                        |
                                              scheduled automatic publishing
                                                                        |
                                                      administrator approval
```

- **aiogram v3** provides the administrator bot and channel publishing.
- **Telethon** reads public Telegram channels through a separate, read-only session.
- **SQLAlchemy async** stores channels, sources, items, schedules, and audit events.
- **APScheduler** runs idempotent fetch, process, publish, and cleanup jobs.

## Setup

### 1. Create and authorize the bot

1. Create a bot with [@BotFather](https://t.me/BotFather).
2. Put its token in `.env` as `BOT_TOKEN`.
3. Put the numeric Telegram user IDs allowed to administer it in `ADMIN_IDS`.
4. Add the bot to each target channel as an administrator with permission to post.

### 2. Configure public Telegram ingestion

This is required only for public Telegram channels used as sources:

1. Create an application at <https://my.telegram.org> under *API development tools*.
2. Set `TELETHON_API_ID` and `TELETHON_API_HASH` in `.env`.
3. Complete the one-time login:

   ```bash
   python telethon_login.py
   # or
   docker compose run --rm bot python telethon_login.py
   ```

Use a separate account for this read-only session. If it is not configured,
RSS and YouTube feed ingestion and all publishing features continue to work.

### 3. Start the app

```bash
cp .env.example .env
docker compose up -d --build
```

Or with Python 3.11+:

```bash
pip install -r requirements.txt
python main.py
```

Set `DRY_RUN=true` initially to route previews to administrators without
publishing them to target channels.

### 4. Optional demo data

```bash
python seed.py --channel-id -1001234567890 --title "My Channel"
```

## Administration

Open the bot and run `/admin`:

- **Channels** configures automatic or approval publishing, schedules, quiet
  hours, daily caps, watermarking, and sources.
- **Sources** adds RSS, public Telegram, or YouTube sources with fetch intervals,
  keyword filters, priority weights, and deterministic test previews.
- **Queue** sends queued items into the approval flow.
- **Compose** publishes manually entered content.
- **Stats** reports published posts by source and dropped duplicates.

At each schedule slot, the highest-priority queued item is selected by source
weight and then recency. Automatic channels publish it directly. Approval
channels send a draft with Publish, Edit, and Reject actions. Drafts expire after
24 hours. Quiet hours and daily caps are always enforced.

Fixed schedules and quiet hours use the host's local time. Set `TZ` in the
container environment when needed.

## Deduplication

1. Exact deduplication uses SHA-256 over normalized text and URL, enforced by a
   unique database constraint during ingestion.
2. Fuzzy deduplication uses trigram Jaccard similarity against the latest
   `DEDUP_WINDOW` items in the target channel. Configure the threshold with
   `TRIGRAM_THRESHOLD`.

Both stages are local and deterministic.

## Storage

SQLite is the default. Runtime files live under `./data`, including the database,
Telethon session, downloaded media, and logs. For Postgres, set a SQLAlchemy
async URL such as:

```text
DB_URL=postgresql+asyncpg://channelrelay:channelrelay@db:5432/channelrelay
```

## Responsible Use

Source attribution is added whenever a source URL is available. Only ingest and
republish content when you have permission to do so. Public Telegram sources are
supported; private channel scraping is deliberately unsupported.

## Project Layout

```text
bot/
  handlers/            administrator UI and approval flow
  jobs/                fetch, process, publish, cleanup, and scheduler jobs
  locales/             English and Farsi UI strings
  models/              channels, sources, items, and audit events
  services/
    ingest/            RSS, YouTube feed, and public Telegram ingestion
    dedup/             exact-hash and trigram deduplication
    publish/           Telegram formatting, media, watermark, and publishing
    processing.py      deterministic pass-through preparation
main.py                application entrypoint
telethon_login.py      one-time public-channel reader login
seed.py                optional demo channel and RSS sources
```

---

### Built by Nima Zare

**Nima Zare** — Full-Stack Developer & Product Builder · Shiraz, Iran · remote worldwide

- Portfolio: [nimabuild.podu.dev](https://nimabuild.podu.dev/)
- GitHub: [@nima1991zare](https://github.com/nima1991zare)
- LinkedIn: [nima-zare-dev](https://www.linkedin.com/in/nima-zare-dev/)
- Email: nima1991zare@gmail.com
