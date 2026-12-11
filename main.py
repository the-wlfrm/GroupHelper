import os
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand
from aiogram.client.default import DefaultBotProperties

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.handlers import daily_helpers_send, register_handlers

import logging
import asyncio
load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

async def set_commands(bot: Bot):
    commands = [
        BotCommand(command="help", description="Показать список всех команд"),
        BotCommand(command="stats", description="Посмотреть статистику дежурств"),
        BotCommand(command="replace", description="Заменить дежурного"),
        BotCommand(command="pause", description="Приостановить назначения"),
        BotCommand(command="resume", description="Возобновить назначения"),
        BotCommand(command="skip", description="Пропустить нынешний день"),
        BotCommand(command="absent", description="Указать отсутствующих"),
        BotCommand(command="omissions", description="Статистика отсутствующих"),
        BotCommand(command="schedule", description="Дежурные на завтра")
    ]
    await bot.set_my_commands(commands)

async def run():
    register_handlers(dp)

    scheduler = AsyncIOScheduler(timezone="Europe/Moscow")
    scheduler.add_job(daily_helpers_send, "cron", hour=0, minute=1, args=[bot])
    scheduler.start()

    dp.startup.register(set_commands)

    await dp.start_polling(bot)

if __name__ == "__main__":
    logging = logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("\nSTOP.\n")
