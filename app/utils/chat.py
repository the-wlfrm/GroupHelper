import logging

from aiogram.enums import ChatType
from aiogram.types import Message

log = logging.getLogger(__name__)


async def deliver_private(msg: Message, text: str, reply_markup=None) -> None:
    if msg.chat.type == ChatType.PRIVATE:
        await msg.answer(text, reply_markup=reply_markup)
        return

    try:
        await msg.bot.send_message(
            chat_id=msg.from_user.id,
            text=text,
            reply_markup=reply_markup,
        )
    except Exception as e:
        log.warning(f"DM to {msg.from_user.id} failed: {e}")
        await msg.reply(
            "⚠️ Не могу написать в ЛС — нажми /start в личном чате с ботом и повтори команду"
        )
        return

    try:
        await msg.delete()
    except Exception as e:
        log.warning(f"delete command msg failed: {e}")