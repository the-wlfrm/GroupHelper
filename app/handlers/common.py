from aiogram.types import Message

from app.config import HELP_TEXT


async def cmd_help(msg: Message) -> None:
    await msg.answer(HELP_TEXT)