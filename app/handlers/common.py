from aiogram.types import Message

from app.utils.chat import deliver_private
from app.config import HELP_TEXT_USER, HELP_TEXT_ADMIN
from app.utils.formatters import is_general

async def cmd_start(msg: Message) -> None:
    if is_general(msg.from_user.id):
        await msg.answer(HELP_TEXT_ADMIN)
    else:
        await msg.answer(HELP_TEXT_USER)

async def cmd_help(msg: Message) -> None:
    if is_general(msg.from_user.id):
        await deliver_private(msg, HELP_TEXT_ADMIN)
    else:
        await deliver_private(msg, HELP_TEXT_USER)