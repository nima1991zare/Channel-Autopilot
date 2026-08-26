"""رشته‌های فارسی — Farsi strings."""

STRINGS: dict[str, str] = {
    # common
    "common.saved": "✅ ذخیره شد.",
    "common.cancelled": "لغو شد.",
    "common.not_found": "پیدا نشد — احتمالاً حذف شده است.",
    # dashboard
    "dash.title": "🤖 <b>خلبان خودکار کانال — داشبورد</b>",
    "dash.dry_run_on": "🧪 <b>حالت آزمایشی (DRY RUN) فعال است</b> — هیچ‌چیز در کانال‌ها منتشر نمی‌شود.",
    "dash.no_channels": "هنوز کانالی ندارید. از «📢 کانال‌ها → ➕» اضافه کنید.",
    "dash.channel_row": (
        "{state} <b>{title}</b> [{mode}] — صف: {queued}، "
        "در انتظار تأیید: {pending}، امروز: {today}/{cap}"
    ),
    "dash.ai_today": "🧠 مصرف امروز automation: {tokens_in} ورودی / {tokens_out} خروجی توکن (~${cost})",
    # keyboards
    "kb.channels": "📢 کانال‌ها",
    "kb.queue": "📥 صف",
    "kb.compose": "✍️ ارسال دستی",
    "kb.stats": "📊 آمار",
    "kb.refresh": "🔄 به‌روزرسانی",
    "kb.back": "◀️ بازگشت",
    "kb.add_channel": "➕ افزودن کانال",
    "kb.mode_auto": "🚀 حالت: خودکار",
    "kb.mode_approval": "🙋 حالت: تأیید ادمین",
    "kb.enabled": "🟢 فعال",
    "kb.disabled": "⏸ متوقف",
    "kb.tone": "🎙 لحن کانال",
    "kb.lang": "🌐 زبان: {lang}",
    "kb.schedule": "🗓 زمان‌بندی",
    "kb.quiet": "😴 ساعات سکوت",
    "kb.cap": "📈 سقف: {cap} در روز",
    "kb.watermark": "{state} واترمارک",
    "kb.pipeline": "🧠 خط لوله automation",
    "kb.sources": "📡 منابع",
    "kb.delete": "🗑 حذف",
    "kb.confirm_delete": "🗑 بله، حذف شود",
    "kb.cancel": "✖️ انصراف",
    "kb.pipe_summarize": "خلاصه‌سازی",
    "kb.pipe_rewrite": "بازنویسی (لحن)",
    "kb.pipe_translate": "ترجمه",
    "kb.pipe_emoji": "ایموجی",
    "kb.pipe_attribution": "ذکر منبع",
    "kb.pipe_hashtags": "#️⃣ هشتگ‌ها: {n}",
    "kb.pipe_summary_len": "📏 طول خلاصه: {n}",
    "kb.add_source": "➕ افزودن منبع",
    "kb.src_type_rss": "📰 RSS",
    "kb.src_type_telegram": "📣 تلگرام",
    "kb.src_type_youtube": "▶️ یوتیوب",
    "kb.src_pause": "⏸ توقف",
    "kb.src_resume": "▶️ ادامه",
    "kb.src_test": "🧪 دریافت آزمایشی",
    "kb.src_interval": "⏱ هر {n} دقیقه",
    "kb.src_weight": "⚖️ وزن: {n}",
    "kb.src_filters": "🔍 فیلترها",
    "kb.approve": "✅ انتشار",
    "kb.edit": "✏️ ویرایش",
    "kb.reject": "🗑 رد",
    "kb.queue_next": "📤 {title}: ارسال پیش‌نویس بعدی ({count} در صف)",
    "kb.post_now": "🚀 انتشار فوری",
    "kb.stats_7d": "۷ روز",
    "kb.stats_30d": "۳۰ روز",
    # channels
    "channel.list_title": "📢 <b>کانال‌های مقصد</b>",
    "channel.detail": (
        "📢 <b>{title}</b>\n"
        "شناسه: <code>{tg_id}</code>\n"
        "حالت: <b>{mode}</b> | زبان: <b>{lang}</b>\n"
        "زمان‌بندی: {schedule}\n"
        "ساعات سکوت: {quiet} | سقف: {cap} در روز\n\n"
        "🎙 لحن: <i>{tone}</i>"
    ),
    "channel.tone_default": "(پیش‌فرض: خنثی، روشن و مختصر)",
    "channel.add_prompt": (
        "یک پیام از کانال مقصد فوروارد کنید، یا @نام‌کاربری یا شناسه عددی "
        "(-100…) آن را بفرستید.\n\n⚠️ ربات باید از قبل ادمین کانال با مجوز "
        "ارسال پیام باشد."
    ),
    "channel.not_admin": (
        "❌ من ادمین <b>{title}</b> نیستم (یا اجازه ارسال ندارم). "
        "ربات را با مجوز «ارسال پیام» ادمین کنید و دوباره تلاش کنید."
    ),
    "channel.resolve_failed": "❌ کانال پیدا نشد: {error}",
    "channel.already_added": "این کانال قبلاً اضافه شده است: <b>{title}</b>",
    "channel.added": "✅ کانال <b>{title}</b> اضافه شد.",
    "channel.tone_prompt_ask": (
        "پرامپت لحن جدید را بفرستید (توضیح صدای کانال)، مثلاً «لحن خودمانی خبر "
        "تکنولوژی، جمله‌های کوتاه و کوبنده».\nبرای بازگشت به پیش‌فرض «-» بفرستید."
    ),
    "channel.lang_ask": "کد زبان مقصد را بفرستید، مثلاً <code>fa</code> یا <code>en</code>.",
    "channel.lang_invalid": "لطفاً یک کد زبان ۲ تا ۵ حرفی بفرستید (مثلاً fa ،en).",
    "channel.schedule_ask": (
        "زمان‌بندی را بفرستید:\n"
        "• <code>interval 60</code> — هر ۶۰ دقیقه\n"
        "• <code>fixed 09:00,13:30,19:00</code> — در ساعت‌های مشخص"
    ),
    "channel.schedule_invalid": "قالب: <code>interval 60</code> یا <code>fixed 09:00,18:00</code>.",
    "channel.quiet_ask": (
        "ساعات سکوت را به شکل <code>00:00-08:00</code> بفرستید "
        "(در این بازه چیزی منتشر نمی‌شود) یا <code>off</code> برای غیرفعال‌سازی."
    ),
    "channel.quiet_invalid": "قالب: <code>00:00-08:00</code> یا <code>off</code>.",
    "channel.cap_ask": "حداکثر تعداد پست در روز را بفرستید (۱ تا ۲۰۰).",
    "channel.cap_invalid": "لطفاً عددی بین ۱ تا ۲۰۰ بفرستید.",
    "channel.pipeline_title": (
        "🧠 <b>خط لوله automation</b>\nمراحل را برای این کانال روشن/خاموش کنید. تعداد "
        "هشتگ و طول خلاصه بین مقادیر ازپیش‌تعریف‌شده می‌چرخد."
    ),
    "channel.delete_confirm": "این کانال با همه منابع و آیتم‌هایش حذف شود؟",
    "channel.deleted": "کانال حذف شد.",
    # sources
    "source.list_title": "📡 <b>منابع {title}</b>",
    "source.detail": (
        "📡 <b>{name}</b>\n"
        "نوع: {type}\nآدرس: <code>{url}</code>\n"
        "بازه: هر {interval} دقیقه | وزن: {weight}\n"
        "شامل: {include}\nمستثنی: {exclude}\n"
        "آخرین دریافت: {last}\nآخرین خطا: {error}"
    ),
    "source.pick_type": "چه نوع منبعی؟",
    "source.telethon_disabled": (
        "منابع تلگرامی به یوزربات Telethon نیاز دارند. ابتدا TELETHON_API_ID / "
        "TELETHON_API_HASH را تنظیم و وارد شوید (راهنما در README)."
    ),
    "source.url_ask_rss": "آدرس فید RSS/Atom را بفرستید.",
    "source.url_ask_telegram": "هندل کانال عمومی را بفرستید، مثلاً <code>@durov</code> یا لینک t.me.",
    "source.url_ask_youtube": "کانال یوتیوب را بفرستید: @هندل، آدرس کانال یا شناسه …UC.",
    "source.url_invalid": "درست به نظر نمی‌رسد — یک آدرس یا @هندل بفرستید.",
    "source.added": "✅ منبع اضافه شد. در نوبت بعدی دریافت می‌شود.",
    "source.interval_ask": "بازه دریافت را به دقیقه بفرستید (۱ تا ۱۰۰۸۰).",
    "source.interval_invalid": "لطفاً عددی بین ۱ تا ۱۰۰۸۰ (دقیقه) بفرستید.",
    "source.weight_ask": "وزن اولویت را بفرستید (۱ تا ۱۰۰). بیشتر = انتشار زودتر.",
    "source.weight_invalid": "لطفاً عددی بین ۱ تا ۱۰۰ بفرستید.",
    "source.filters_ask": (
        "فیلتر کلیدواژه‌ها را بفرستید:\n<code>include: automation, robots\nexclude: شایعه</code>\n"
        "برای پاک‌کردن همه فیلترها «-» بفرستید."
    ),
    "source.test_running": "در حال دریافت آزمایشی…",
    "source.test_failed": "❌ دریافت آزمایشی ناموفق بود: {error}",
    "source.test_empty": "دریافت انجام شد اما هیچ موردی از فیلترها عبور نکرد.",
    "source.test_result": "🧪 <b>نتیجه آزمایشی {name}</b> (پردازش کامل):",
    "source.delete_confirm": "این منبع حذف شود؟",
    "source.deleted": "منبع حذف شد.",
    # queue / approval
    "queue.title": "📥 <b>نمای کلی صف</b>",
    "queue.row": "• <b>{title}</b> — در صف: {queued}، در انتظار تأیید: {pending}",
    "queue.empty": "صف خالی است.",
    "queue.draft_sent": "پیش‌نویس برای ادمین‌ها ارسال شد.",
    "approval.header": "📝 <b>پیش‌نویس #{item}</b> ← {channel}{note}",
    "approval.gone": "این پیش‌نویس دیگر در انتظار نیست (رسیدگی شده یا منقضی شده).",
    "approval.published": "✅ پیش‌نویس #{item} منتشر شد.",
    "approval.publish_failed": "❌ انتشار پیش‌نویس #{item} ناموفق بود — هشدارها را ببینید.",
    "approval.rejected": "🗑 پیش‌نویس #{item} رد شد.",
    "approval.rejected_short": "رد شد.",
    "approval.edit_prompt": (
        "متن اصلاح‌شده پیش‌نویس #{item} را بفرستید. قالب‌بندی شما (بولد، لینک) حفظ می‌شود."
    ),
    "approval.expired": "⌛ پیش‌نویس #{item} پس از ۲۴ ساعت منقضی و رد شد.",
    # compose
    "compose.pick_channel": "کجا منتشر شود؟",
    "compose.send_content": "پست را بفرستید: متن، یا عکس با کپشن.",
    "compose.preview": "👀 <b>پیش‌نمایش</b>",
    "compose.done": "✅ منتشر شد.",
    "compose.failed": "❌ انتشار ناموفق بود — هشدارها را ببینید.",
    # stats
    "stats.title": "📊 <b>آمار — {days} روز گذشته</b>",
    "stats.posts_header": "پست‌های منتشرشده به تفکیک منبع:",
    "stats.dedup": "♻️ موارد تکراری حذف‌شده: <b>{count}</b>",
    "stats.automation": "🧠 توکن‌های automation: {tokens_in} ورودی / {tokens_out} خروجی (~${cost})",
    # posts / alerts
    "post.source": "منبع",
    "item.ai_failed_note": "⚠️ هوش مصنوعی ناموفق بود — محتوای خام",
    "dry_run.prefix": "🧪 <b>[آزمایشی]</b> در حالت واقعی در <b>{channel}</b> منتشر می‌شد:",
    "alert.no_rights": (
        "🚨 نمی‌توانم در <b>{channel}</b> پست بگذارم — دسترسی ادمین ندارم. "
        "به ربات مجوز «ارسال پیام» بدهید."
    ),
    "alert.publish_failed": "🚨 انتشار آیتم #{item} ناموفق بود: {error}",
    "alert.job_failing": (
        "🚨 وظیفه <code>{job}</code> {count} بار پیاپی ناموفق بوده است.\n"
        "آخرین خطا: {error}"
    ),
}
