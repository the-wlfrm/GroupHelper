import os
import json
import logging

from collections import Counter
from datetime import date

from aiogram.enums import parse_mode
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher
from aiogram.types import Message, LinkPreviewOptions
from aiogram.filters import Command, CommandObject
load_dotenv()
log = logging.getLogger(__name__)

CHAT_ID = int(os.environ["CHAT_ID"])
HELPERS_TO_DAY = 2

HELP_TEXT = """🤖 <b>Команды бота:</b>\n
/replace - команды для замены
/stats - статистика дежурств
/help - это сообщение
/pause - приостановить назначения
/resume - возобновить назначения
"""
    # "/skip — пропустить ближайший день\n"

# JSON loaders
def load_helpers_list() -> list[dict]:
    with open("app/helpers.json", "r", encoding="utf-8") as f:
        return json.load(f)

def load_state() -> dict:
    try:
        with open("app/state.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {
            "paused": False,
            "order": load_helpers_list(),
            "history": [],
            "last_schedule_date": None,
        }

def save_state(state: dict) -> None:
    with open("app/state.json", "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)

# Formatted
def person_link(person: dict) -> str:
    name = person["full_name"]
    if person.get("username"):
        return f'<a href="https://t.me/{person["username"]}">{name}</a>'
    if person.get("user_id"):
        return f'<a href="tg://user?id={person["user_id"]}">{name}</a>'
    return name

def format_text(person: dict, header: str) -> str:
    return f"{header}\n- {person_link(person)}"

# Helps func

async def _unpin_previous(bot: Bot, state: dict):
    prev_id = state.get("pinned_message_id")
    if not prev_id:
        return
    try:
        await bot.unpin_chat_message(chat_id=CHAT_ID, message_id=prev_id)
    except Exception as e:
        log.error(e)

    state["pinned_message_id"] = None

async def _send_and_pin(bot: Bot, state: dict, text: str):
    msg = await bot.send_message(
        chat_id=CHAT_ID,
        text=text,
        disable_notification=True,
        link_preview_options=LinkPreviewOptions(is_disabled=True)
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

async def _refresh_pinned(bot: Bot, state: dict):
    msg_id = state["pinned_message_id"]
    if not msg_id:
        return

    helpers = state["order"][:HELPERS_TO_DAY]
    if not helpers:
        return

    lines = ["📋<b>Сегодня дежурят:</b>"]
    for p in helpers:
        lines.append(f"• {person_link(p)}")
    text = "\n".join(lines)

    try:
        await bot.edit_message_text(
            chat_id=CHAT_ID,
            message_id=msg_id,
            text=text,
            link_preview_options=LinkPreviewOptions(is_disabled=True)
        )
        log.info(f"Закреп - {msg_id} (обновлён)")
        return
    except Exception as e:
        log.error(e)


# Bussines logical

def _find_by_spec(order: list[dict], spec: str) -> int | None:
    spec = spec.strip()

    if spec.startswith("#") and spec[1:].isdigit():
        idx = int(spec[1:]) - 1
        return idx if 0 <= idx < len(order) else None

    target = spec.lstrip("@#").lower()
    for i, p in enumerate(order):
        if p.get("username") and p["username"].lower() == target:
            return i
        if p.get("user_id") and str(p["user_id"]) == target:
            return i
        if target in p["full_name"].lower():
            return i
    return None


async def daily_helpers_send(bot: Bot):
    today = date.today().isoformat()
    state = load_state()

    if state["paused"]:
        return
    if state.get("last_schedule_date") == today:
        return

    if state.get("last_schedule_date") is not None:
        state["order"] = (
            state["order"][HELPERS_TO_DAY:] + state["order"][:HELPERS_TO_DAY]
        )

    helpers = state["order"][:HELPERS_TO_DAY]
    lines = ["<b>Сегодня дежурят:</b>"]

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



async def cmd_help(msg: Message):
    await msg.answer(HELP_TEXT)

async def cmd_stats(msg: Message):
    state = load_state()
    counts = Counter(h["person"] for h in state["history"])
    if not counts:
        await msg.answer("⛔️ <b>Еще никто не дежурил!</b>")
        return

    lines = ["📊 <b>Статистика дежурств:</b>\n"]
    for name, count in counts.most_common():
        lines.append(f"- {name} (<b>{count}</b>)")
    await msg.answer("\n".join(lines))

async def cmd_replace(msg: Message, command: CommandObject):
    if not command.args:
        await msg.answer(
            "⚙️ <b>Использование</b>:\n\n"
            "/replace @old @new — поменять двух человек местами\n\n"
            "/replace #1 @user — заменить сегодняшнего первого\n\n"
            "/replace #2 @user — заменить сегодняшнего второго"
        )
        return

    state = load_state()
    order = state["order"]
    today = date.today().isoformat()

    raw = command.args.strip()
    if " / " in raw:
        parts = [s.strip() for s in raw.split(" / ", 1)]
    else:
        parts = raw.split()

    if len(parts) != 2:
        await msg.reply("‼️ <b>Нужно ровно два аргумента!</b>")
        return

    idx_a = _find_by_spec(order, parts[0])
    idx_b = _find_by_spec(order, parts[1])

    if idx_a is None:
        await msg.reply(f"👤 <b>Не нашел '{parts[0]}</b>'")
        return
    if idx_b is None:
        await msg.reply(f"👤 <b>Не нашел '{parts[1]}</b>'")
        return

    if idx_a == idx_b:
        await msg.reply("👤 <b>Это один и тот-же человек!</b>")
        return

    order[idx_a], order[idx_b] = order[idx_b], order[idx_a]

    if idx_a < HELPERS_TO_DAY or idx_b < HELPERS_TO_DAY:
        state["history"] = [h for h in state["history"] if h["date"] != today]
        for p in order[:HELPERS_TO_DAY]:
            state["history"].append({"date": today, "person": p["full_name"]})

    save_state(state)
    await _refresh_pinned(msg.bot, state)

    helpers_today = order[:HELPERS_TO_DAY]
    lines = ["✅ <b>Готово</b> ✅", "📋 <b>Сегодня дежурят:</b>"]
    for p in helpers_today:
        lines.append(f"- {p['full_name']}")
    await msg.reply("\n".join(lines))

async def cmd_pause(msg: Message):
    state = load_state()

    if state["paused"]:
        await msg.reply("⏱️ <b>Я уже на паузе. Не тыкай</b>")
        return
    state["paused"] = True
    save_state(state)
    if state["paused"]:
        log.info("(state.json) - paused = True")
        await msg.reply("⏱️ <b>На паузе.</b>")
    else:
        await msg.reply("⏱️ <b>Не удалось поставить на паузу...</b>")

async def cmd_resume(msg: Message):
    state = load_state()
    if not state["paused"]:
        await msg.reply("⏱️ <b>Я уже работаю!</b>")
        return

    state["paused"] = False
    save_state(state)
    if not state["paused"]:
        log.info("(state.json) - paused = False")
        await msg.reply("⏱️ <b>Я запущен.\n‼️ Убери газяву с кнопки</b>")
    else:
        await msg.reply("⏱️ <b>Мне не удалось запуститься...</b>")


# async def cmd_chatid(msg: Message):
#     await msg.answer(f"chat_id: {msg.chat.id}")

# Register

def register_handlers(dp: Dispatcher):
    dp.message.register(cmd_help, Command("help"))
    dp.message.register(cmd_stats, Command("stats"))
    dp.message.register(cmd_replace, Command("replace"))
    dp.message.register(cmd_pause, Command("pause"))
    dp.message.register(cmd_resume, Command("resume"))
    # dp.message.register(cmd_chatid, Command("chatid"))