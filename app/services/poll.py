import logging
from datetime import datetime

from aiogram import Bot

from app.config import TIMEZONE
from app.storage.json_storage import (
    load_poll_today,
    save_poll_today,
    load_poll_archive,
    save_poll_archive,
    load_helpers_list,
)
from app.keyboards import poll_keyboard

log = logging.getLogger(__name__)

def _archive_previous(data: dict) -> None:
    date = data.get("date")
    if not date or not data.get("responses"):
        return
    archive = load_poll_archive()
    archive[date] = {
        "responses": data["responses"],
        "helpers_snapshot": data.get("helpers_snapshot", []),
    }
    save_poll_archive(archive)
    log.info(f"Poll archived: {date} ({len(data['responses'])} responses)")

async def daily_poll_send(bot: Bot) -> None:
    now = datetime.now(TIMEZONE)
    if now.weekday() == 6:
        log.info("Sunday — skipping daily_poll_send")
        return

    today = now.date().isoformat()
    data = load_poll_today()
    if data.get("date") and data["date"] != today:
        _archive_previous(data)
        data = {"date": today, "responses": {}, "pending_reason": []}
    elif data.get("date") is None:
        data["date"] = today

    helpers = load_helpers_list()
    data["helpers_snapshot"] = [
        {"user_id": h.get("user_id"), "full_name": h["full_name"]}
        for h in helpers
    ]
    save_poll_today(data)

    sent, failed, skipped = 0, 0, 0

    for h in helpers:
        user_id = h.get("user_id")
        if not user_id:
            log.warning(f"No user_id - {user_id}")
            skipped += 1
            continue

        if str(user_id) in data["responses"]:
            skipped += 1
            continue

        try:
            await bot.send_message(
                chat_id=h["user_id"],
                text=(
                    f"👋 Доброе утро, <b>{h['full_name']}</b>!\n\n"
                    "Жду твою отметку:"
                ),
                reply_markup=poll_keyboard()
            )
            sent += 1
        except Exception as e:
            log.error(f"Failed poll DM to user_id={user_id}: {e}")
            failed += 1

    log.info(f"Poll sent: {sent} ok, {failed} failed, {skipped} skipped")


