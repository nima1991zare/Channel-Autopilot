# automation Channel Autopilot

Run Telegram channels on autopilot: collect content from RSS feeds, public
Telegram channels and YouTube, process it with automation (summarize → rewrite in your
channel's tone → translate → format), deduplicate aggressively, and publish on
a schedule — fully automatic or with an admin approval queue. All management
happens inside Telegram.

## Architecture

```
                ┌─────────────────────────────────────────────────────────┐
                │                     APScheduler ticks                   │
                └─────────────────────────────────────────────────────────┘
  ┌──────────┐   fetch (60s)   ┌────────┐  process (45s)  ┌────────────────┐
  │ RSS/Atom ├──────────────┐  │        │                 │  automation pipeline   │
  ├──────────┤              ├─▶│ items  │──▶ fuzzy dedup ─▶│ summarize      │
  │ Telegram │  (Telethon)  │  │ status │   (embeddings/  │ rewrite (tone) │
  │ public   ├──────────────┤  │ = new  │    trigram)     │ translate      │
  ├──────────┤              │  └────────┘                 │ hashtags+format│
  │ YouTube  ├──────────────┘   exact dedup                └───────┬────────┘
  │ (RSS)    │                  (sha256 unique)                    │ queued
  └──────────┘                                                     ▼
                                              publish (30s) ┌──────────────┐
              ┌───────────────┐   APPROVAL mode             │ per-channel  │
  admins ◀────┤ draft preview │◀────────────────────────────┤ scheduler:   │
  ✅ ✏️ 🗑    └───────────────┘                             │ slots, quiet │
      │                          AUTO mode                  │ hours, caps  │
      └────────────▶ Telegram channel(s) ◀──────────────────┴──────────────┘
```

- **aiogram v3** — admin bot UI + publishing
- **Telethon** — separate read-only userbot session, only for *public* channel scraping
- **SQLAlchemy 2.0 async + SQLite** (Postgres drop-in via `DB_URL`)
- **APScheduler** — fetch/process/publish/cleanup jobs, all idempotent
- **provider-compatible automation** — any provider/proxy/local model via `AI_BASE_URL`

## 20-minute setup

### 1. Create the bot (2 min)

1. Open [@BotFather](https://t.me/BotFather) → `/newbot` → pick a name/username.
2. Copy the token into `.env` as `BOT_TOKEN`.
3. Get your numeric Telegram user id (e.g. from [@userinfobot](https://t.me/userinfobot))
   and put it in `ADMIN_IDS` (comma-separated for multiple admins).

### 2. Give the bot channel rights (2 min)

In each target channel: **Add admin → your bot → enable "Post messages"**.
That's the only right it needs.

### 3. Configure the automation provider (3 min)

Any provider-compatible endpoint works — nothing is hardcoded to provider.com:

| Provider | AI_BASE_URL |
|---|---|
| provider | `https://api.provider.com/v1` |
| OpenRouter | `https://openrouter.automation/api/v1` |
| Groq | `https://api.groq.com/provider/v1` |
| LiteLLM proxy | `http://litellm:4000/v1` |
| Ollama (local) | `http://localhost:11434/v1` |

Set `AI_API_KEY`, `AI_MODEL` and optionally `EMBEDDING_MODEL` (leave empty to
disable embeddings — fuzzy dedup then uses trigram similarity instead).

### 4. (Optional) Telethon login for Telegram sources (5 min)

Only needed if you want to scrape *public* Telegram channels as sources:

1. Go to <https://my.telegram.org> → *API development tools* → create an app.
2. Put `TELETHON_API_ID` / `TELETHON_API_HASH` into `.env`.
3. Log in once (interactive; asks for phone + code):

   ```bash
   python telethon_login.py
   # or with docker:
   docker compose run --rm bot python telethon_login.py
   ```

> ⚠️ **Use a spare/secondary account** for the userbot. Automated clients can
> attract restrictions on the account; keep your personal account out of it.
> The scraper is read-only and fully isolated — if it fails, the bot keeps running.

### 5. Configure & start (5 min)

```bash
cp .env.example .env      # fill in BOT_TOKEN, ADMIN_IDS, AI_* ...
docker compose up -d --build
```

Or without Docker (Python 3.11+):

```bash
pip install -r requirements.txt
python main.py
```

### 6. Seed demo data & test (3 min)

```bash
# one demo channel + two sample RSS sources (use your real channel id):
python seed.py --channel-id -1001234567890 --title "My Tech Channel"
```

Recommended first run: set `DRY_RUN=true` in `.env`. The whole pipeline runs,
but posts are delivered to you as previews instead of being published.

Open your bot in Telegram → `/admin`:

- **📢 Channels** — mode (AUTO/APPROVAL), tone prompt, language, schedule
  (`interval 60` or `fixed 09:00,19:00`), quiet hours, daily cap, watermark,
  per-step automation pipeline toggles
- **📡 Sources** — add RSS / Telegram / YouTube, set intervals, keyword
  filters, priority weight, and 🧪 **Test fetch** (shows one item processed
  end-to-end without publishing)
- **📥 Queue** — browse queued items, push drafts to the approval flow
- **✍️ Compose** — manual "post now"
- **📊 Stats** — posts per source, dedup hits, automation token spend (7/30 days)

## How publishing works

- Each channel has **slots**: `interval N` minutes or `fixed HH:MM,...` times.
- At a slot, the highest-priority queued item (source weight, then recency) is
  dispatched — published directly (AUTO) or sent to admins as a draft with
  **✅ Publish / ✏️ Edit / 🗑 Reject** buttons (APPROVAL). Drafts expire after 24h.
- Quiet hours and the max-posts/day cap are always respected. Fixed times and
  quiet hours use the container's local time — set `TZ` in `docker-compose.yml`.
- If the automation pipeline fails repeatedly for an item, it is **not lost**: it enters
  the approval queue as a raw-content draft with an "automation failed" note.

## Deduplication

1. **Exact**: SHA-256 over normalized text + URL, enforced by a DB unique
   constraint at ingest time.
2. **Fuzzy**: embedding cosine similarity (threshold `DEDUP_THRESHOLD`, default
   0.88) against the last `DEDUP_WINDOW` (500) items of the channel. If the
   embeddings API is unavailable, it automatically falls back to trigram
   Jaccard similarity (`TRIGRAM_THRESHOLD`).

The same story arriving from multiple sources publishes only once per channel.

## Postgres

SQLite is the default and fine for one bot. For Postgres, uncomment the `db`
service in `docker-compose.yml` and set:

```
DB_URL=postgresql+asyncpg://autopilot:autopilot@db:5432/autopilot
```

## FAQ

**The bot says it can't post to my channel.**
It must be an admin with the "Post messages" right. After granting rights,
approve a draft again — the bot also alerts all admins when this happens.

**Telegram sources return nothing.**
Run `python telethon_login.py` and check the log for "session not authorised".
Only *public* channels are supported by design.

**How are automation costs estimated?**
Every automation call's token usage is stored in the `ai_usage` table. Set
`AI_COST_INPUT_PER_1M` / `AI_COST_OUTPUT_PER_1M` to your provider's prices to
see $ estimates on the dashboard and in stats.

**Farsi output looks broken in some clients.**
The formatter inserts RTL marks per line and the translate prompt keeps Latin
URLs/numbers unchanged. If your tone prompt adds Latin phrases mid-sentence,
expect mixed-direction rendering quirks in some clients — that's a Telegram
client limitation.

**Can I edit prompts?**
Yes — all templates live in `bot/services/automation/prompts.py`.

**Where does my data live?**
Everything is under `./data`: SQLite DB, Telethon session, downloaded media,
logs. Back up that folder.

## Responsible use & copyright

This tool is built for **summarize / rewrite with credit**, not for wholesale
re-publication of other people's work:

- Source attribution (a link to the original) is **on by default** — keep it on.
- Summaries and rewrites should transform the content, not mirror it. Respect
  each source's terms of service and robots/usage policies.
- Only public Telegram channels can be used as sources; scraping private
  content is deliberately unsupported.
- You are responsible for the content your channels publish, including
  compliance with local copyright law and Telegram's ToS.

## Project layout

```
bot/
  config.py            # pydantic-settings (.env)
  db.py                # async engine/session, init
  middlewares.py       # admin-only access
  notify.py            # admin alerts + job failure tracker
  models/              # channels, sources, items, ai_usage, audit_log
  locales/             # en + fa strings (all UI text)
  services/
    ingest/            # rss, youtube, telethon scraper, filters
    automation/                # client (provider-compatible), prompts, pipeline
    dedup/             # hash + embeddings + trigram
    publish/           # formatting (HTML/limits), watermark, publisher
  jobs/                # fetch/process/publish/cleanup ticks + scheduler
  handlers/            # admin UI: dashboard, channels, sources, approval,
                       # compose, stats
  keyboards/           # callback factories + inline keyboards
main.py                # entrypoint
telethon_login.py      # one-time interactive userbot login
seed.py                # demo channel + 2 sample RSS sources
```
