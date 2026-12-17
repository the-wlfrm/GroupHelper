from aiogram import Dispatcher
from aiogram.filters import Command

from app.handlers import absences, common, helpers


def register_handlers(dp: Dispatcher) -> None:
    dp.message.register(common.cmd_help, Command("help"))
    dp.message.register(helpers.cmd_stats, Command("stats"))
    dp.message.register(helpers.cmd_replace, Command("replace"))
    dp.message.register(helpers.cmd_pause, Command("pause"))
    dp.message.register(helpers.cmd_resume, Command("resume"))
    dp.message.register(helpers.cmd_skip, Command("skip"))
    dp.message.register(absences.cmd_absence, Command("absent"))
    dp.message.register(absences.cmd_absences_stats, Command("omissions"))
    dp.message.register(helpers.cmd_schedule_helpers, Command("schedule"))