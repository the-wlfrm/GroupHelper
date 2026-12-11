import os
import json
import logging

from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo

# from aiogram.enums import parse_mode
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher
from aiogram.types import Message, LinkPreviewOptions
from aiogram.filters import Command, CommandObject

load_dotenv()
log = logging.getLogger(__name__)

CHAT_ID = int(os.environ["CHAT_ID"])
GENERAL_IDS = set(map(int, os.getenv("GENERAL_IDS").split(",")))
HELPERS_TO_DAY = 2
TIMEZONE = ZoneInfo("Europe/Moscow")

HELP_TEXT = """🤖 <b>Команды бота:</b>\n
🗂️ <b>Информация:</b>
/stats - статистика дежурств
/omissions - статистика отсутствующих
/schedule - дежурные на след.день
/help - это сообщение

▶️ <b>Контроль:</b>
/absent - указать отсутствующих
/replace - команды для замены
/pause - приостановить назначения
/resume - возобновить назначения
/skip - пропустить нынешний день
"""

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

def load_absenses_list() -> dict:
    try:
        with open("app/absenses.json", "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}

def save_absenses(absenses: dict) -> None:
    with open("app/absenses.json", "w", encoding="utf-8") as f:
        json.dump(absenses, f, ensure_ascii=False, indent=2)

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

def is_general(user_id: int) -> bool:
    return user_id in GENERAL_IDS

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
            link_preview_options=LinkPreviewOptions(is_disabled=True)
        )
        log.info(f"Закреп - {msg_id} (обновлён)")
        return
    except Exception as e:
        log.error(e)

# Levenshtein Algorithm
def levenshtein_distance(s1: str, s2: str) -> int:
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)

    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]

def find_student(query: str, students: list[dict]) -> str | None:
    query = query.lower()
    best_match = None
    min_dist = float('inf')

    for student in students:
        full_name = student["full_name"]
        surname = full_name.split()[0]

        dist_full = levenshtein_distance(query, full_name)
        dist_surname = levenshtein_distance(query, surname)

        current_dist = min(dist_full, dist_surname)

        if current_dist < min_dist:
            min_dist = current_dist
            best_match = full_name

    if min_dist <= 3:
        return best_match
    return None

# Business logical

# def _find_by_spec(order: list[dict], spec: str) -> int | None:
#     spec = spec.strip()
#
#     if spec.startswith("#") and spec[1:].isdigit():
#         idx = int(spec[1:]) - 1
#         return idx if 0 <= idx < len(order) else None
#
#     target = spec.lstrip("@#").lower()
#     for i, p in enumerate(order):
#         if p.get("username") and p["username"].lower() == target:
#             return i
#         if p.get("user_id") and str(p["user_id"]) == target:
#             return i
#         if target in p["full_name"].lower():
#             return i
#     return None


async def daily_helpers_send(bot: Bot):
    today = datetime.now(TIMEZONE).date().isoformat()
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
            "/replace #1 - Заменить первого на следующего дежурного\n\n"
            "/replace #2 - Заменить второго на следующего дежурного\n\n"
        )
        return

    arg = command.args.strip().lstrip("#@")

    if arg not in ("1" , "2"):
        await msg.reply("⛔️ <b>Выбери номер дежурного: 1 или 2!</b>")
        return

    slot = int(arg) - 1

    state = load_state()
    today = datetime.now(TIMEZONE).date().isoformat()

    if state["paused"]:
        await msg.reply("⏱️ <b>Бот на паузе, замена невозможна</b>")
        return

    await daily_helpers_send(msg.bot)

    state = load_state()
    order = state["order"]

    if len(order) <= HELPERS_TO_DAY:
        await msg.reply("⛔️ <b>В очереди нет других людей!</b>")
        return

    replaced_person = order.pop(slot)
    next_person = order.pop(HELPERS_TO_DAY - 1)
    order.insert(slot, next_person)
    order.append(replaced_person)

    state["history"] = [
        h for h in state["history"]
        if not (h["date"] == today and h["person"] == replaced_person["full_name"])
    ]
    state["history"].append({"date": today, "person": next_person["full_name"]})

    save_state(state)
    await _refresh_pinned(msg.bot, state)

    helpers_today = order[:HELPERS_TO_DAY]
    lines = ["✅ <b>Готово</b> ✅\n", "📋 <b>Сегодня дежурят:</b>\n"]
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

async def cmd_skip(msg: Message):
    state = load_state()
    today = datetime.now(TIMEZONE).date().isoformat()

    if state["paused"]:
        await msg.reply("⏱️ <b>Бот на паузе. Не тыкай</b>")
        return

    if state.get("last_schedule_date") != today:
        await msg.reply("⛔️ <b>Дежурные еще не назначены!</b>")
        return

    state["history"] = [h for h in state["history"] if h["date"] != today]
    state["skip_next_rotation"] = True

    save_state(state)
    msg_id = state.get("pinned_message_id")
    if msg_id:
        helpers = state["order"][:HELPERS_TO_DAY]
        lines = ["▶️ <b>Дежурство на сегодня отменено!</b>\n", "<b>Эти же дежурные остаются на завтра:</b>"]
        for h in helpers:
            lines.append(f"- {person_link(h)}")
        text = "\n".join(lines)
        try:
            await msg.bot.edit_message_text(
                chat_id=CHAT_ID,
                message_id=msg_id,
                text=text,
                link_preview_options=LinkPreviewOptions(is_disabled=True)
            )
        except Exception as e:
            log.error(f"Не удалось обновить закреп: {e}")

    await msg.reply("✅ <b>Сегодняшнее дежурство пропущено!\n\nОчередь не сдвинется, эти же люди будут дежурить завтра</b>")


async def cmd_absence(msg: Message, command: CommandObject):
    if not is_general(msg.from_user.id):
        await msg.reply("⛔️ <b>Только староста или зам.старосты может отмечать отсутствующих!</b>")
        return

    if not command.args:
        await msg.reply(
            "⚙️ <b>Использование:</b>\n\n"
            "/absent неуваж Иванов, Петров, Сидоров\n"
            "/absent уваж Иванов Иван, Сидоров\n\n"
            "<i>Имена разделяйте запятыми. \nТип - первым словом.</i>"
        )
        return

    parts = command.args.strip().split(maxsplit=1)

    if len(parts) < 2:
        await msg.reply("⛔️ <b>Не хватает аргументов. Сначала тип (уваж/неуваж), потом фамилии через запятую</b>")
        return

    type_word, name_str = parts[0].lower(), parts[1]

    if "неуваж" in type_word:
        is_excused = False
        type_text = "неуважительный 🔴"
    elif "уваж" in type_word:
        is_excused = True
        type_text = "уважительный 🟢"
    else:
        await msg.reply("⛔️ <b>Не понял тип. Используйте 'уваж'/'неуваж'</b>")
        return

    raw_names = [n for n in name_str.split(",") if n.strip()]
    if not raw_names:
        await msg.reply("⛔️ <b>Не указаны фамилии.</b>")
        return

    state = load_state()
    absences = load_absenses_list()
    students = state.get("order") or load_helpers_list()

    found, not_found = [], []

    for query in raw_names:
        matched = find_student(query, students)
        if matched:
            if matched not in absences:
                absences[matched] = {"excused": 0, "unexcused": 0}
            if is_excused:
                absences[matched]["excused"] += 1
            else:
                absences[matched]["unexcused"] += 1
            found.append(matched)
        else:
            not_found.append(query)

    save_absenses(absences)

    lines = [f"✅ <b>Записал пропуски ({type_text}):</b>\n"]
    for name in found:
        lines.append(f"- {name}")

    if not_found:
        lines.append(f"\n⚠️ <b>Не нашёл (проверьте опечатки):</b>")
        for name in not_found:
            lines.append(f"- {name}")

    await msg.reply("\n".join(lines))

async def cmd_absences_stats(msg: Message):
    absences = load_absenses_list()

    if not absences:
        await msg.reply("📊 <b>Пока нет записей об отсутствиях!</b>")
        return

    sorted_absences = sorted(
        absences.items(),
        key=lambda item: (item[1]["excused"], item[1]["unexcused"]),
        reverse=True
    )
    lines = ["📊 <b>Статистика отсутствий:</b>\n"]
    for name, data in sorted_absences:
        lines.append(
            f"👤 <b>{name}</b>\n"
            f"🟢 Уваж: {data['excused']} | 🔴 Неуваж: {data['unexcused']}\n"
        )

    await msg.answer("\n".join(lines))

async def cmd_schedule_helpers(msg: Message):
    state = load_state()
    p = state["order"]

    if state["skip_next_rotation"]:
        await msg.reply(
            "📋 <b>Завтра дежурят:\n\n</b>"
            f"- {person_link(p[0])}\n"
            f"- {person_link(p[1])}",
            link_preview_options=LinkPreviewOptions(is_disabled=True)
        )
    else:
        await msg.reply(
            "📋 <b>Завтра дежурят:\n\n</b>"
            f"- {person_link(p[2])}\n"
            f"- {person_link(p[3])}",
            link_preview_options=LinkPreviewOptions(is_disabled=True)
        )

# async def cmd_chatid(msg: Message):
#     await msg.answer(f"chat_id: {msg.chat.id}")

# Register

def register_handlers(dp: Dispatcher):
    dp.message.register(cmd_help, Command("help"))
    dp.message.register(cmd_stats, Command("stats"))
    dp.message.register(cmd_replace, Command("replace"))
    dp.message.register(cmd_pause, Command("pause"))
    dp.message.register(cmd_resume, Command("resume"))
    dp.message.register(cmd_skip, Command("skip"))
    dp.message.register(cmd_absence, Command("absent"))
    dp.message.register(cmd_absences_stats, Command("omissions"))
    dp.message.register(cmd_schedule_helpers, Command("schedule"))
    # dp.message.register(cmd_chatid, Command("chatid"))