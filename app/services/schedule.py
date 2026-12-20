import logging
from datetime import datetime

from aiogram import Bot
from aiogram.types import LinkPreviewOptions

from app.config import CHAT_ID, HELPERS_TO_DAY, TIMEZONE
from app.storage.json_storage import load_state, save_state
from app.utils.formatters import person_link

log = logging.getLogger(__name__)


async def _unpin_previous(bot: Bot, state: dict) -> None:
    prev_id = state.get("pinned_message_id")
    if not prev_id:
        return
    try:
        await bot.unpin_chat_message(chat_id=CHAT_ID, message_id=prev_id)
    except Exception as e:
        log.error(e)
    state["pinned_message_id"] = None


async def _send_and_pin(bot: Bot, state: dict, text: str) -> None:
    msg = await bot.send_message(
        chat_id=CHAT_ID,
        text=text,
        disable_notification=True,
        link_preview_options=LinkPreviewOptions(is_disabled=True),
    )
    try:
        await bot.pin_chat_message(
            chat_id=CHAT_ID,
            message_id=msg.message_id,
            disable_notification=True,
        )
    except Exception as e:
        log.error(e)
    state["pinned_message_id"] = msg.message_id


async def _refresh_pinned(bot: Bot, state: dict) -> None:
    msg_id = state.get("pinned_message_id")
    if not msg_id:
        return

    helpers = state["order"][:HELPERS_TO_DAY]
    if not helpers:
        return

    lines = ["📋 <b>Сегодня дежурят:</b>\n"]
    for p in helpers:
        lines.append(f"- {person_link(p)}")
    text = "\n".join(lines)

    try:
        await bot.edit_message_text(
            chat_id=CHAT_ID,
            message_id=msg_id,
            text=text,
            link_preview_options=LinkPreviewOptions(is_disabled=True),
        )
        log.info(f"Закреп - {msg_id} (обновлён)")
    except Exception as e:
        log.error(e)


async def daily_helpers_send(bot: Bot) -> None:
    now = datetime.now(TIMEZONE)

    if now.weekday() == 6:
        log.info("Sunday — skipping daily_helpers_send")
        return

    today = now.date().isoformat()
    state = load_state()

    if state["paused"]:
        return
    if state.get("last_schedule_date") == today:
        return

    if state.get("skip_next_rotation"):
        state["skip_next_rotation"] = False
        log.info("skip rotation")
    elif state.get("last_schedule_date") is not None:
        state["order"] = (
            state["order"][HELPERS_TO_DAY:] + state["order"][:HELPERS_TO_DAY]
        )

    helpers = state["order"][:HELPERS_TO_DAY]
    lines = ["📋 <b>Сегодня дежурят:</b>\n"]
    for h in helpers:
        lines.append(f"- {person_link(h)}")
    text = "\n".join(lines)

    await _unpin_previous(bot, state)

    try:
        await _send_and_pin(bot, state, text)
    except Exception as e:
        log.error(e)
        return

    for h in helpers:
        state["history"].append({"date": today, "person": h["full_name"]})
    state["last_schedule_date"] = today
    save_state(state)