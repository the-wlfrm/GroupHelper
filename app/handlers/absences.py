from aiogram.filters import CommandObject
from aiogram.types import Message

from app.storage.json_storage import (
    load_absenses_list,
    load_helpers_list,
    load_state,
    save_absenses,
)
from app.utils.formatters import is_general
from app.utils.levenshtein import find_student


async def cmd_absence(msg: Message, command: CommandObject) -> None:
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
        await msg.reply(
            "⛔️ <b>Не хватает аргументов. Сначала тип (уваж/неуваж), потом фамилии через запятую</b>"
        )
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
        lines.append("\n⚠️ <b>Не нашёл (проверьте опечатки):</b>")
        for name in not_found:
            lines.append(f"- {name}")

    await msg.reply("\n".join(lines))


async def cmd_absences_stats(msg: Message) -> None:
    absences = load_absenses_list()
    if not absences:
        await msg.reply("📊 <b>Пока нет записей об отсутствиях!</b>")
        return

    sorted_absences = sorted(
        absences.items(),
        key=lambda item: (item[1]["excused"], item[1]["unexcused"]),
        reverse=True,
    )
    lines = ["📊 <b>Статистика отсутствий:</b>\n"]
    for name, data in sorted_absences:
        lines.append(
            f"👤 <b>{name}</b>\n"
            f"🟢 Уваж: {data['excused']} | 🔴 Неуваж: {data['unexcused']}\n"
        )

    await msg.answer("\n".join(lines))