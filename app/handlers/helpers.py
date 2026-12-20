import logging
from collections import Counter
from datetime import datetime

from aiogram.filters import CommandObject
from aiogram.types import LinkPreviewOptions, Message

from app.config import CHAT_ID, HELPERS_TO_DAY, TIMEZONE
from app.services.schedule import _refresh_pinned, daily_helpers_send
from app.storage.json_storage import load_state, save_state
from app.utils.formatters import person_link

log = logging.getLogger(__name__)


async def cmd_stats(msg: Message) -> None:
    state = load_state()
    counts = Counter(h["person"] for h in state["history"])
    if not counts:
        await msg.answer("⛔️ <b>Еще никто не дежурил!</b>")
        return

    lines = ["📊 <b>Статистика дежурств:</b>\n"]
    for name, count in counts.most_common():
        lines.append(f"- {name} (<b>{count}</b>)")
    await msg.answer("\n".join(lines))


async def cmd_replace(msg: Message, command: CommandObject) -> None:
    if not command.args:
        await msg.answer(
            "⚙️ <b>Использование</b>:\n\n"
            "/replace #1 - Заменить первого на следующего дежурного\n\n"
            "/replace #2 - Заменить второго на следующего дежурного\n\n"
        )
        return

    arg = command.args.strip().lstrip("#@")
    if arg not in ("1", "2"):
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


async def cmd_pause(msg: Message) -> None:
    state = load_state()
    if state["paused"]:
        await msg.reply("⏱️ <b>Я уже на паузе. Не тыкай</b>")
        return

    state["paused"] = True
    save_state(state)
    log.info("(state.json) - paused = True")
    await msg.reply("⏱️ <b>На паузе.</b>")


async def cmd_resume(msg: Message) -> None:
    state = load_state()
    if not state["paused"]:
        await msg.reply("⏱️ <b>Я уже работаю!</b>")
        return

    state["paused"] = False
    save_state(state)
    log.info("(state.json) - paused = False")
    await msg.reply("⏱️ <b>Я запущен.\n‼️ Убери газяву с кнопки</b>")


async def cmd_skip(msg: Message) -> None:
    state = load_state()
    now = datetime.now(TIMEZONE)
    today = now.date().isoformat()
    is_saturday = now.weekday() == 5

    if state["paused"]:
        await msg.reply("⏱️ <b>Бот на паузе. Не тыкай</b>")
        return

    if state.get("last_schedule_date") != today:
        await msg.reply("⛔️ <b>Дежурные еще не назначены!</b>")
        return

    state["history"] = [h for h in state["history"] if h["date"] != today]
    state["skip_next_rotation"] = True
    save_state(state)

    keep_label = (
        "Эти же дежурные остаются на понедельник:"
        if is_saturday
        else "Эти же дежурные остаются на завтра:"
    )

    msg_id = state.get("pinned_message_id")
    if msg_id:
        helpers = state["order"][:HELPERS_TO_DAY]
        lines = [
            "▶️ <b>Дежурство на сегодня отменено!</b>\n",
            f"<b>{keep_label}</b>",
        ]
        for h in helpers:
            lines.append(f"- {person_link(h)}")
        try:
            await msg.bot.edit_message_text(
                chat_id=CHAT_ID,
                message_id=msg_id,
                text="\n".join(lines),
                link_preview_options=LinkPreviewOptions(is_disabled=True),
            )
        except Exception as e:
            log.error(f"Не удалось обновить закреп: {e}")

    tail = (
        "Очередь не сдвинется, эти же люди будут дежурить в понедельник"
        if is_saturday
        else "Очередь не сдвинется, эти же люди будут дежурить завтра"
    )
    await msg.reply(
        f"✅ <b>Сегодняшнее дежурство пропущено!\n\n{tail}</b>"
    )


async def cmd_schedule_helpers(msg: Message) -> None:
    now = datetime.now(TIMEZONE)
    if now.weekday() == 5:
        await msg.reply("⛔️ <b>В воскресенье дежурства нет.</b>")
        return

    state = load_state()
    p = state["order"]

    if state.get("skip_next_rotation"):
        await msg.reply(
            "📋 <b>Завтра дежурят:\n\n</b>"
            f"- {person_link(p[0])}\n"
            f"- {person_link(p[1])}",
            link_preview_options=LinkPreviewOptions(is_disabled=True),
        )
    else:
        await msg.reply(
            "📋 <b>Завтра дежурят:\n\n</b>"
            f"- {person_link(p[2])}\n"
            f"- {person_link(p[3])}",
            link_preview_options=LinkPreviewOptions(is_disabled=True),
        )