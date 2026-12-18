import logging
from datetime import datetime

from aiogram.enums import ChatType
from aiogram.filters import CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from app.config import TIMEZONE
from app.keyboards.admin import (
    archive_day_keyboard,
    archive_list_keyboard,
    today_keyboard,
)
from app.keyboards.poll import poll_answered_keyboard, poll_keyboard
from app.storage.json_storage import (
    load_helpers_list,
    load_poll_archive,
    load_poll_today,
    save_poll_today,
)
from app.utils.chat import deliver_private
from app.utils.formatters import is_general

log = logging.getLogger(__name__)


class PollStates(StatesGroup):
    waiting_reason = State()


def _today_iso() -> str:
    return datetime.now(TIMEZONE).date().isoformat()


def _find_helper(user_id: int, helpers: list[dict]) -> dict | None:
    for h in helpers:
        if h.get("user_id") and int(h["user_id"]) == user_id:
            return h
    return None


def _normalize_status(r: dict) -> str:
    if "status" in r:
        return r["status"]
    return "here" if r.get("will_come") else "no"


def _record(user_id: int, status: str) -> tuple[dict | None, str | None]:
    today = _today_iso()
    data = load_poll_today()

    if data.get("date") != today:
        return None, "Опрос уже неактуален"

    helper = _find_helper(user_id, load_helpers_list())
    if not helper:
        return None, "Тебя нет в списке дежурных"

    data["responses"][str(user_id)] = {
        "full_name": helper["full_name"],
        "status": status,
        "reason": None,
        "responded_at": datetime.now(TIMEZONE).isoformat(),
    }
    pending = data.setdefault("pending_reason", [])
    if user_id in pending:
        pending.remove(user_id)

    save_poll_today(data)
    return helper, None


async def _safe_answer(
    cb: CallbackQuery,
    text: str | None = None,
    show_alert: bool = False,
) -> None:
    try:
        await cb.answer(text, show_alert=show_alert)
    except Exception as e:
        log.warning(f"callback.answer failed: {e}")


def _render_summary(helpers: list[dict], responses: dict, title: str) -> str:
    here, late, no, silent = [], [], [], []
    no_without_reason = []

    helper_uids = {str(h.get("user_id")) for h in helpers if h.get("user_id")}

    for h in helpers:
        uid = str(h.get("user_id"))
        if not uid:
            continue
        r = responses.get(uid)
        if r is None:
            silent.append(h["full_name"])
            continue
        status = _normalize_status(r)
        if status == "here":
            here.append(h["full_name"])
        elif status == "late":
            if r.get("reason"):
                late.append(f"<b>{h['full_name']}</b> — {r['reason']}")
            else:
                late.append(f"<b>{h['full_name']}</b>")
                no_without_reason.append(h["full_name"])
        elif status == "no":
            if r.get("reason"):
                no.append(f"<b>{h['full_name']}</b> — {r['reason']}")
            else:
                no.append(f"<b>{h['full_name']}</b>")
                no_without_reason.append(h["full_name"])

    for uid, r in responses.items():
        if uid in helper_uids:
            continue
        status = _normalize_status(r)
        name = r.get("full_name", "?")
        if status == "here":
            here.append(name)
        elif status == "late":
            if r.get("reason"):
                late.append(f"<b>{name}</b> — {r['reason']}")
            else:
                late.append(f"<b>{name}</b>")
        elif status == "no":
            if r.get("reason"):
                no.append(f"<b>{name}</b> — {r['reason']}")
            else:
                no.append(f"<b>{name}</b>")

    lines = [title, ""]

    if here:
        lines.append(f"✅ <b>На паре ({len(here)}):</b>")
        lines += [f"- {n}" for n in here]
        lines.append("")

    if late:
        lines.append(f"🕐 <b>Опаздывают ({len(late)}):</b>")
        lines += [f"- {n}" for n in late]
        lines.append("")

    if no:
        lines.append(f"❌ <b>Не придут ({len(no)}):</b>")
        lines += [f"- {l}" for l in no]
        lines.append("")

    lines.append(f"⏳ <b>Молчат ({len(silent)}):</b>")
    if silent:
        lines += [f"- {n}" for n in silent]
    else:
        lines.append("<i>все ответили</i>")

    if no_without_reason:
        lines.append("")
        lines.append(f"⚠️ Не указали причину: {', '.join(no_without_reason)}")

    return "\n".join(lines).rstrip()


def _render_today() -> str:
    today = _today_iso()
    data = load_poll_today()
    if data.get("date") != today:
        return "📊 Опрос на сегодня ещё не запускался."
    helpers = data.get("helpers_snapshot") or load_helpers_list()
    return _render_summary(
        helpers,
        data.get("responses", {}),
        f"📊 <b>Сводка на {today}</b>",
    )


async def cb_poll_here(cb: CallbackQuery, state: FSMContext) -> None:
    helper, error = _record(cb.from_user.id, "here")
    if error:
        await _safe_answer(cb, error, show_alert=True)
        return
    await _safe_answer(cb)
    await state.clear()
    try:
        await cb.message.edit_text(
            f"✅ Отлично, <b>{helper['full_name']}</b>, записал что ты на паре!",
            reply_markup=poll_answered_keyboard(),
        )
    except Exception as e:
        log.warning(f"edit_text failed: {e}")


async def cb_poll_late(cb: CallbackQuery, state: FSMContext) -> None:
    user_id = cb.from_user.id
    today = _today_iso()
    data = load_poll_today()

    if data.get("date") != today:
        await _safe_answer(cb, "Опрос уже неактуален", show_alert=True)
        return

    helper = _find_helper(user_id, load_helpers_list())
    if not helper:
        await _safe_answer(cb, "Тебя нет в списке дежурных", show_alert=True)
        return

    await _safe_answer(cb)

    data["responses"][str(user_id)] = {
        "full_name": helper["full_name"],
        "status": "late",
        "reason": None,
        "responded_at": datetime.now(TIMEZONE).isoformat(),
    }
    pending = data.setdefault("pending_reason", [])
    if user_id not in pending:
        pending.append(user_id)
    save_poll_today(data)

    await state.set_state(PollStates.waiting_reason)
    try:
        await cb.message.edit_text(
            "🕐 Понял. Напиши, пожалуйста, <b>причину опоздания</b> одним сообщением.\n\n"
            "<i>Чтобы отменить — отправь /cancel</i>"
        )
    except Exception as e:
        log.warning(f"edit_text failed: {e}")


async def cb_poll_no(cb: CallbackQuery, state: FSMContext) -> None:
    user_id = cb.from_user.id
    today = _today_iso()
    data = load_poll_today()

    if data.get("date") != today:
        await _safe_answer(cb, "Опрос уже неактуален", show_alert=True)
        return

    helper = _find_helper(user_id, load_helpers_list())
    if not helper:
        await _safe_answer(cb, "Тебя нет в списке дежурных", show_alert=True)
        return

    await _safe_answer(cb)

    data["responses"][str(user_id)] = {
        "full_name": helper["full_name"],
        "status": "no",
        "reason": None,
        "responded_at": datetime.now(TIMEZONE).isoformat(),
    }
    pending = data.setdefault("pending_reason", [])
    if user_id not in pending:
        pending.append(user_id)
    save_poll_today(data)

    await state.set_state(PollStates.waiting_reason)
    try:
        await cb.message.edit_text(
            "❌ Понял. Напиши, пожалуйста, <b>причину отсутствия</b> одним сообщением.\n\n"
            "<i>Чтобы отменить — отправь /cancel</i>"
        )
    except Exception as e:
        log.warning(f"edit_text failed: {e}")


async def cb_poll_edit(cb: CallbackQuery, state: FSMContext) -> None:
    today = _today_iso()
    data = load_poll_today()

    if data.get("date") != today:
        await _safe_answer(cb, "Опрос уже неактуален", show_alert=True)
        return

    await _safe_answer(cb)

    data["responses"].pop(str(cb.from_user.id), None)
    pending = data.setdefault("pending_reason", [])
    if cb.from_user.id in pending:
        pending.remove(cb.from_user.id)
    save_poll_today(data)

    await state.clear()
    try:
        await cb.message.edit_text("✏️ Ок, выбери заново:", reply_markup=poll_keyboard())
    except Exception as e:
        log.warning(f"edit_text failed: {e}")


async def msg_poll_reason(msg: Message, state: FSMContext) -> None:
    user_id = msg.from_user.id
    text = (msg.text or "").strip()

    if text.startswith("/"):
        await state.clear()
        await msg.answer(
            "Ок, отменил. Если что — нажми кнопку ещё раз.",
            reply_markup=poll_answered_keyboard(),
        )
        return

    today = _today_iso()
    data = load_poll_today()

    if data.get("date") != today:
        await state.clear()
        await msg.answer("Опрос уже неактуален.")
        return

    response = data["responses"].get(str(user_id))
    status = _normalize_status(response) if response else None
    if not response or status not in ("no", "late"):
        await state.clear()
        await msg.answer(
            "Что-то пошло не так — нажми кнопку в опросе ещё раз.",
            reply_markup=poll_answered_keyboard(),
        )
        return

    if not text:
        await msg.answer("Пустая причина — напиши текстом.")
        return

    response["status"] = status
    response["reason"] = text
    pending = data.setdefault("pending_reason", [])
    if user_id in pending:
        pending.remove(user_id)
    save_poll_today(data)

    await state.clear()
    answer = (
        "✅ Записал причину опоздания. Спасибо!"
        if status == "late"
        else "✅ Записал причину. Спасибо!"
    )
    await msg.answer(answer, reply_markup=poll_answered_keyboard())


async def cmd_today_poll(msg: Message) -> None:
    if not is_general(msg.from_user.id):
        if msg.chat.type == ChatType.PRIVATE:
            await msg.reply("⛔️ Только староста или зам.старосты может смотреть сводку!")
        return
    await deliver_private(msg, _render_today(), today_keyboard())


async def cmd_archive_poll(msg: Message, command: CommandObject) -> None:
    if not is_general(msg.from_user.id):
        if msg.chat.type == ChatType.PRIVATE:
            await msg.reply("⛔️ Нет доступа")
        return

    if command.args:
        await _show_archive_day(msg, command.args.strip())
        return

    archive = load_poll_archive()
    if not archive:
        await deliver_private(msg, "📦 Архив пуст")
        return

    dates = sorted(archive.keys(), reverse=True)[:20]
    await deliver_private(
        msg,
        "📦 <b>Архив опросов. Выбери дату:</b>",
        archive_list_keyboard(dates),
    )


async def _show_archive_day(msg: Message, date: str) -> None:
    archive = load_poll_archive()
    entry = archive.get(date)
    if not entry:
        await deliver_private(msg, f"Нет данных за {date}")
        return

    dates_sorted = sorted(archive.keys())
    idx = dates_sorted.index(date)
    prev_date = dates_sorted[idx - 1] if idx > 0 else None
    next_date = dates_sorted[idx + 1] if idx < len(dates_sorted) - 1 else None

    helpers = entry.get("helpers_snapshot") or []
    text = _render_summary(
        helpers,
        entry.get("responses", {}),
        f"📦 <b>Архив за {date}</b>",
    )
    await deliver_private(msg, text, archive_day_keyboard(prev_date, next_date))


async def cb_admin_today(cb: CallbackQuery) -> None:
    if not is_general(cb.from_user.id):
        await _safe_answer(cb, "⛔️ Нет доступа", show_alert=True)
        return
    await _safe_answer(cb, "Обновлено")
    try:
        await cb.message.edit_text(_render_today(), reply_markup=today_keyboard())
    except Exception:
        pass


async def cb_admin_archive_list(cb: CallbackQuery) -> None:
    if not is_general(cb.from_user.id):
        await _safe_answer(cb, "⛔️ Нет доступа", show_alert=True)
        return

    archive = load_poll_archive()
    if not archive:
        await _safe_answer(cb, "Архив пуст", show_alert=True)
        return

    await _safe_answer(cb)
    dates = sorted(archive.keys(), reverse=True)[:20]
    try:
        await cb.message.edit_text(
            "📦 <b>Архив опросов. Выбери дату:</b>",
            reply_markup=archive_list_keyboard(dates),
        )
    except Exception as e:
        log.warning(f"edit_text failed: {e}")


async def cb_admin_archive_day(cb: CallbackQuery) -> None:
    if not is_general(cb.from_user.id):
        await _safe_answer(cb, "⛔️ Нет доступа", show_alert=True)
        return

    date = cb.data.split(":", 2)[2]
    archive = load_poll_archive()
    entry = archive.get(date)
    if not entry:
        await _safe_answer(cb, "Нет данных за эту дату", show_alert=True)
        return

    await _safe_answer(cb)

    dates_sorted = sorted(archive.keys())
    idx = dates_sorted.index(date)
    prev_date = dates_sorted[idx - 1] if idx > 0 else None
    next_date = dates_sorted[idx + 1] if idx < len(dates_sorted) - 1 else None

    helpers = entry.get("helpers_snapshot") or []
    text = _render_summary(
        helpers,
        entry.get("responses", {}),
        f"📦 <b>Архив за {date}</b>",
    )
    try:
        await cb.message.edit_text(
            text,
            reply_markup=archive_day_keyboard(prev_date, next_date),
        )
    except Exception as e:
        log.warning(f"edit_text failed: {e}")