import logging

from aiogram.enums import ChatType
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from app.services.broadcast import broadcast_message
from app.utils.chat import deliver_private
from app.utils.formatters import is_general

log = logging.getLogger(__name__)

class AdminStates(StatesGroup):
    waiting_broadcast = State()

def _extract_text(msg: Message) -> str | None:
    text = msg.text or msg.caption
    return text.strip() if text else None

async def cmd_broadcast(msg: Message, state: FSMContext) -> None:
    if not is_general(msg.from_user.id):
        if not msg.chat.type == ChatType.PRIVATE:
            await msg.reply("⛔️ Нет доступа")
        return

    await state.set_state(AdminStates.waiting_broadcast)
    await deliver_private(
        msg,
        "✉️ <b>Режим рассылки</b>\n\n"
        "Пришли сообщение, которое нужно разослать всем из списка.\n"
        "Можно просто текстом или ответом (reply) на готовое сообщение.\n\n"
        "<i>Для отмены — /cancel</i>",
    )

async def msg_broadcast_capture(msg: Message, state: FSMContext) -> None:
    if (msg.text or "").strip().startswith("/"):
        await state.clear()
        await deliver_private(msg, "Ок, рассылка отменена.")
        return

    text = _extract_text(msg)
    if not text:
        await deliver_private(msg, "⚠️ Нужен текст или подпись. Попробуй ещё раз или /cancel.")
        return

    sender = msg.from_user
    label = f"@{sender.username}" if sender.username else sender.full_name
    signature = f"\n\n<i>- {label}</i>"

    await state.clear()
    await deliver_private(msg, "⏳ Рассылаю...")

    result = await broadcast_message(msg.bot, text + signature, msg.from_user.id)

    await deliver_private(
        msg,
        f"✅ <b>Рассылка завершена</b>\n"
        f"Отправлено: <b>{result['sent']}</b>\n"
        f"Не доставлено: <b>{result['failed']}</b>",
    )