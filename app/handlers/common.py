from aiogram.types import Message

from app.config import HELP_TEXT_USER, HELP_TEXT_ADMIN
from app.utils.formatters import is_general

async def cmd_start(msg: Message) -> None:
    if is_general(msg.from_user.id):
        await msg.answer(HELP_TEXT_ADMIN)
    else:
        await msg.answer(HELP_TEXT_USER)

async def cmd_help(msg: Message) -> None:
    await msg.answer(HELP_TEXT_ADMIN)