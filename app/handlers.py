import os
import json

from collections import Counter
from datetime import date, datetime

from aiogram import Bot, Dispatcher
from aiogram.types import Message
from aiogram.filters import Command

HELP_TEXT = """
    "<b>Команды бота:</b>\n\n"
    "/stats — посмотреть статистику дежурств\n"
    "/help — это сообщение"
"""
    # "/pause — приостановить назначения\n"
    # "/resume — возобновить назначения\n"
    # "/skip — пропустить ближайший день\n"
    # "/replace Имя — заменить сегодняшнего дежурного\n"

# JSON loaders
def load_helpers_list() -> list[dict]:
    with open("helpers.json", "r", encoding="utf-8") as f:
        return json.load(f)

def load_state() -> dict:
    try:
        with open("state.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {
            "paused": False,
            "order": load_helpers_list(),
            "history": [],
            "last_schedule_date": None,
        }

def save_state(state: dict) -> None:
    with open("state.json", "w", encoding="utf-8") as f:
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

# Bussines logical
async def daily_helpers_send(bot: Bot):
    today = date.today().isoformat()
    state = load_state()

    if state["paused"]:
        return
    if state.get("last_schedule_date") == today:
        return

    if state.get("last_schedule_date") is not None:
        state["order"].append(state["order"].pop(0))

    person = state["order"][0]
    await bot.send_message(
        chat_id=os.environ["BOT_TOKEN"],
        text=format_text(person, "<b>Сегодня дежурит:</b>"),
    )
    state["history"].append({"date": today, "person": person["full_name"]})
    state["last_schedule_date"] = today
    save_state(state)

async def cmd_help(msg: Message):
    await msg.answer(HELP_TEXT)

async def cmd_stats(msg: Message):
    state = load_state()
    counts = Counter(h["history"] for h in state["history"])
    if not counts:
        await msg.answer("Еще никто не дежурил!")
        return

    lines = ["<b>Статистика дежурств:</b>\n"]
    for name, count in counts.most_common():
        lines.append(f"- {name} (<b>{count}</b>)")
    await msg.answer("\n".join(lines))


# Register

def register_handlers(dp: Dispatcher):
    dp.message.register(cmd_help, Command("help"))
    dp.message.register(cmd_stats, Command("stats"))
