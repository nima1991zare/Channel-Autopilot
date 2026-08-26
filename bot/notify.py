"""Broadcast messages to all configured admins (errors, alerts, previews)."""

from __future__ import annotations

from aiogram import Bot
from loguru import logger

from bot.config import get_settings


async def notify_admins(bot: Bot, text: str, **kwargs: object) -> None:
    """Best-effort broadcast to every admin. Never raises."""
    for admin_id in get_settings().admin_ids:
        try:
            await bot.send_message(admin_id, text, **kwargs)  # type: ignore[arg-type]
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not notify admin {}: {}", admin_id, exc)


class JobFailureTracker:
    """Tracks consecutive job failures; alerts admins on repeated failures."""

    THRESHOLD = 3

    def __init__(self) -> None:
        self._failures: dict[str, int] = {}

    def ok(self, job: str) -> None:
        self._failures.pop(job, None)

    async def failed(self, job: str, bot: Bot, error: str) -> None:
        count = self._failures.get(job, 0) + 1
        self._failures[job] = count
        logger.error("Job {} failed ({} in a row): {}", job, count, error)
        # alert at the threshold, then every 10th failure — no spam
        if count == self.THRESHOLD or (count > self.THRESHOLD and count % 10 == 0):
            from bot.locales import t

            await notify_admins(
                bot,
                t("alert.job_failing", job=job, count=count, error=error[:500]),
            )


failure_tracker = JobFailureTracker()
