"""English strings."""

STRINGS: dict[str, str] = {
    # common
    "common.saved": "✅ Saved.",
    "common.cancelled": "Cancelled.",
    "common.not_found": "Not found — it may have been deleted.",
    # dashboard
    "dash.title": "🤖 <b>Channel Autopilot — Dashboard</b>",
    "dash.dry_run_on": "🧪 <b>DRY RUN is ON</b> — nothing is posted to channels.",
    "dash.no_channels": "No channels yet. Add one with 📢 Channels → ➕.",
    "dash.channel_row": (
        "{state} <b>{title}</b> [{mode}] — queue: {queued}, "
        "awaiting approval: {pending}, today: {today}/{cap}"
    ),
    "dash.ai_today": "🧠 automation today: {tokens_in} in / {tokens_out} out tokens (~${cost})",
    # keyboards
    "kb.channels": "📢 Channels",
    "kb.queue": "📥 Queue",
    "kb.compose": "✍️ Compose",
    "kb.stats": "📊 Stats",
    "kb.refresh": "🔄 Refresh",
    "kb.back": "◀️ Back",
    "kb.add_channel": "➕ Add channel",
    "kb.mode_auto": "🚀 Mode: AUTO",
    "kb.mode_approval": "🙋 Mode: APPROVAL",
    "kb.enabled": "🟢 Enabled",
    "kb.disabled": "⏸ Paused",
    "kb.tone": "🎙 Tone prompt",
    "kb.lang": "🌐 Lang: {lang}",
    "kb.schedule": "🗓 Schedule",
    "kb.quiet": "😴 Quiet hours",
    "kb.cap": "📈 Cap: {cap}/day",
    "kb.watermark": "{state} Watermark",
    "kb.pipeline": "🧠 automation pipeline",
    "kb.sources": "📡 Sources",
    "kb.delete": "🗑 Delete",
    "kb.confirm_delete": "🗑 Yes, delete",
    "kb.cancel": "✖️ Cancel",
    "kb.pipe_summarize": "Summarize",
    "kb.pipe_rewrite": "Rewrite (tone)",
    "kb.pipe_translate": "Translate",
    "kb.pipe_emoji": "Emoji",
    "kb.pipe_attribution": "Source attribution",
    "kb.pipe_hashtags": "#️⃣ Hashtags: {n}",
    "kb.pipe_summary_len": "📏 Summary length: {n}",
    "kb.add_source": "➕ Add source",
    "kb.src_type_rss": "📰 RSS",
    "kb.src_type_telegram": "📣 Telegram",
    "kb.src_type_youtube": "▶️ YouTube",
    "kb.src_pause": "⏸ Pause",
    "kb.src_resume": "▶️ Resume",
    "kb.src_test": "🧪 Test fetch",
    "kb.src_interval": "⏱ Every {n} min",
    "kb.src_weight": "⚖️ Weight: {n}",
    "kb.src_filters": "🔍 Filters",
    "kb.approve": "✅ Publish",
    "kb.edit": "✏️ Edit",
    "kb.reject": "🗑 Reject",
    "kb.queue_next": "📤 {title}: send next draft ({count} queued)",
    "kb.post_now": "🚀 Post now",
    "kb.stats_7d": "7 days",
    "kb.stats_30d": "30 days",
    # channels
    "channel.list_title": "📢 <b>Target channels</b>",
    "channel.detail": (
        "📢 <b>{title}</b>\n"
        "ID: <code>{tg_id}</code>\n"
        "Mode: <b>{mode}</b> | Language: <b>{lang}</b>\n"
        "Schedule: {schedule}\n"
        "Quiet hours: {quiet} | Cap: {cap}/day\n\n"
        "🎙 Tone: <i>{tone}</i>"
    ),
    "channel.tone_default": "(default: neutral, clear, concise)",
    "channel.add_prompt": (
        "Forward any message from the target channel, or send its @username "
        "or numeric ID (-100…).\n\n⚠️ The bot must already be an admin of the "
        "channel with permission to post."
    ),
    "channel.not_admin": (
        "❌ I'm not an admin of <b>{title}</b> (or can't post there). "
        "Add the bot as admin with 'Post messages' right, then try again."
    ),
    "channel.resolve_failed": "❌ Could not resolve that channel: {error}",
    "channel.already_added": "That channel is already configured: <b>{title}</b>",
    "channel.added": "✅ Channel <b>{title}</b> added.",
    "channel.tone_prompt_ask": (
        "Send the new tone prompt (system prompt describing the channel's voice), "
        "e.g. “casual tech news voice, short punchy sentences”.\nSend “-” to reset "
        "to default."
    ),
    "channel.lang_ask": "Send the target language code, e.g. <code>en</code>, <code>fa</code>, <code>de</code>.",
    "channel.lang_invalid": "Please send a 2–5 letter language code (e.g. en, fa).",
    "channel.schedule_ask": (
        "Send the schedule:\n"
        "• <code>interval 60</code> — every 60 minutes\n"
        "• <code>fixed 09:00,13:30,19:00</code> — at fixed local times"
    ),
    "channel.schedule_invalid": "Format: <code>interval 60</code> or <code>fixed 09:00,18:00</code>.",
    "channel.quiet_ask": (
        "Send quiet hours as <code>00:00-08:00</code> (no posts in this window), "
        "or <code>off</code> to disable."
    ),
    "channel.quiet_invalid": "Format: <code>00:00-08:00</code> or <code>off</code>.",
    "channel.cap_ask": "Send the max number of posts per day (1–200).",
    "channel.cap_invalid": "Please send a number between 1 and 200.",
    "channel.pipeline_title": (
        "🧠 <b>automation pipeline</b>\nToggle steps for this channel. Hashtags count and "
        "summary length cycle through presets."
    ),
    "channel.delete_confirm": "Delete this channel and all its sources/items?",
    "channel.deleted": "Channel deleted.",
    # sources
    "source.list_title": "📡 <b>Sources of {title}</b>",
    "source.detail": (
        "📡 <b>{name}</b>\n"
        "Type: {type}\nURL/handle: <code>{url}</code>\n"
        "Interval: every {interval} min | Weight: {weight}\n"
        "Include: {include}\nExclude: {exclude}\n"
        "Last fetch: {last}\nLast error: {error}"
    ),
    "source.pick_type": "What kind of source?",
    "source.telethon_disabled": (
        "Telegram sources need the Telethon userbot. Set TELETHON_API_ID / "
        "TELETHON_API_HASH and log in first (see README)."
    ),
    "source.url_ask_rss": "Send the RSS/Atom feed URL.",
    "source.url_ask_telegram": "Send the public channel handle, e.g. <code>@durov</code> or t.me link.",
    "source.url_ask_youtube": (
        "Send the YouTube channel: @handle, channel URL or UC… channel ID."
    ),
    "source.url_invalid": "That doesn't look right — send a URL/@handle.",
    "source.added": "✅ Source added. It will be fetched on the next tick.",
    "source.interval_ask": "Send the fetch interval in minutes (1–10080).",
    "source.interval_invalid": "Please send a number of minutes between 1 and 10080.",
    "source.weight_ask": "Send the priority weight (1–100). Higher = published first.",
    "source.weight_invalid": "Please send a number between 1 and 100.",
    "source.filters_ask": (
        "Send keyword filters:\n<code>include: automation, robots\nexclude: rumor</code>\n"
        "Send “-” to clear all filters."
    ),
    "source.test_running": "Running test fetch…",
    "source.test_failed": "❌ Test fetch failed: {error}",
    "source.test_empty": "Fetch OK but no entries passed the filters.",
    "source.test_result": "🧪 <b>Test result for {name}</b> (processed end-to-end):",
    "source.delete_confirm": "Delete this source?",
    "source.deleted": "Source deleted.",
    # queue / approval
    "queue.title": "📥 <b>Queue overview</b>",
    "queue.row": "• <b>{title}</b> — queued: {queued}, awaiting approval: {pending}",
    "queue.empty": "Queue is empty.",
    "queue.draft_sent": "Draft sent to admins.",
    "approval.header": "📝 <b>Draft #{item}</b> → {channel}{note}",
    "approval.gone": "This draft is no longer pending (already handled or expired).",
    "approval.published": "✅ Draft #{item} published.",
    "approval.publish_failed": "❌ Draft #{item} failed to publish — check alerts.",
    "approval.rejected": "🗑 Draft #{item} rejected.",
    "approval.rejected_short": "Rejected.",
    "approval.edit_prompt": (
        "Send the corrected text for draft #{item}. Your formatting (bold, links) "
        "is preserved."
    ),
    "approval.expired": "⌛ Draft #{item} expired after 24h and was rejected.",
    # compose
    "compose.pick_channel": "Where should this be posted?",
    "compose.send_content": "Send the post: text, or a photo with caption.",
    "compose.preview": "👀 <b>Preview</b>",
    "compose.done": "✅ Posted.",
    "compose.failed": "❌ Posting failed — check alerts.",
    # stats
    "stats.title": "📊 <b>Stats — last {days} days</b>",
    "stats.posts_header": "Published posts per source:",
    "stats.dedup": "♻️ Dedup hits (dropped duplicates): <b>{count}</b>",
    "stats.automation": "🧠 automation tokens: {tokens_in} in / {tokens_out} out (~${cost})",
    # posts / alerts
    "post.source": "Source",
    "item.ai_failed_note": "⚠️ automation failed — raw content",
    "dry_run.prefix": "🧪 <b>[DRY RUN]</b> Would post to <b>{channel}</b>:",
    "alert.no_rights": (
        "🚨 I can't post to <b>{channel}</b> — I'm missing admin rights there. "
        "Give the bot 'Post messages' permission."
    ),
    "alert.publish_failed": "🚨 Publishing item #{item} failed: {error}",
    "alert.job_failing": (
        "🚨 Job <code>{job}</code> has failed {count} times in a row.\n"
        "Last error: {error}"
    ),
}
