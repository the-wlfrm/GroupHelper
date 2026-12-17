import asyncio
import logging
import os

from dotenv import load_dotenv

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.types import BotCommand

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.commands import register_handlers
from app.config import TIMEZONE
from app.services.poll import daily_poll_send
from app.services.schedule import daily_helpers_send
from app.storage.json_storage import load_poll_today

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
dp = Dispatcher()

log = logging.getLogger(__name__)


async def set_commands(bot: Bot) -> None:
    commands = [
        BotCommand(command="start", description="Старт"),
        BotCommand(command="help", description="Показать список всех команд"),
        BotCommand(command="stats", description="Посмотреть статистику дежурств"),
        BotCommand(command="replace", description="Заменить дежурного"),
        BotCommand(command="pause", description="Приостановить назначения"),
        BotCommand(command="resume", description="Возобновить назначения"),
        BotCommand(command="skip", description="Пропустить нынешний день"),
        BotCommand(command="absent", description="Указать отсутствующих"),
        BotCommand(command="omissions", description="Статистика отсутствующих"),
        BotCommand(command="schedule", description="Дежурные на завтра"),
        BotCommand(command="today", description="Кто придёт сегодня"),
        BotCommand(command="archive", description="Архив опросов по дате"),
    ]
    await bot.set_my_commands(commands)


async def catch_up_poll() -> None:
    from datetime import datetime

    now = datetime.now(TIMEZONE)
    if now.hour < 6:
        return
    today = now.date().isoformat()
    data = load_poll_today()

    if data.get("date") == today:
        return

    log.info("Catch-up poll: today's poll was missed, running now")
    try:
        await daily_poll_send(bot)
    except Exception as e:
        log.error(f"Catch-up poll failed: {e}")


async def run() -> None:
    register_handlers(dp)

    scheduler = AsyncIOScheduler(timezone="Europe/Moscow")
    scheduler.add_job(daily_helpers_send, "cron", hour=0, minute=1, args=[bot])
    scheduler.add_job(daily_poll_send, "cron", hour=6, minute=1, args=[bot])
    scheduler.start()

    dp.startup.register(set_commands)
    dp.startup.register(catch_up_poll)

    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("\nSTOP.\n")