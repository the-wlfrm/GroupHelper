from aiogram import Dispatcher, F
from aiogram.filters import Command, CommandStart

from app.handlers import absences, admin, common, helpers, poll
from app.handlers.admin import AdminStates
from app.handlers.poll import PollStates
from app.keyboards.callbacks import (
    ADMIN_ARCHIVE_LIST,
    ADMIN_TODAY,
    POLL_EDIT,
    POLL_HERE,
    POLL_LATE,
    POLL_NO,
)

def register_handlers(dp: Dispatcher) -> None:
    dp.message.register(common.cmd_start, CommandStart())
    dp.message.register(common.cmd_help, Command("help"))
    dp.message.register(helpers.cmd_stats, Command("stats"))
    dp.message.register(helpers.cmd_replace, Command("replace"))
    dp.message.register(helpers.cmd_pause, Command("pause"))
    dp.message.register(helpers.cmd_resume, Command("resume"))
    dp.message.register(helpers.cmd_skip, Command("skip"))
    dp.message.register(absences.cmd_absence, Command("absent"))
    dp.message.register(absences.cmd_absences_stats, Command("omissions"))
    dp.message.register(helpers.cmd_schedule_helpers, Command("schedule"))

    dp.message.register(poll.cmd_today_poll, Command("today"))
    dp.message.register(poll.cmd_archive_poll, Command("archive"))

    dp.callback_query.register(poll.cb_poll_here, F.data == POLL_HERE)
    dp.callback_query.register(poll.cb_poll_late, F.data == POLL_LATE)
    dp.callback_query.register(poll.cb_poll_no, F.data == POLL_NO)
    dp.callback_query.register(poll.cb_poll_edit, F.data == POLL_EDIT)

    dp.callback_query.register(poll.cb_admin_archive_list, F.data == ADMIN_ARCHIVE_LIST)
    dp.callback_query.register(
        poll.cb_admin_archive_day,
        F.data.startswith("admin:archive:") & (F.data != ADMIN_ARCHIVE_LIST),
    )
    dp.callback_query.register(poll.cb_admin_today, F.data == ADMIN_TODAY)
    dp.message.register(admin.cmd_broadcast, Command("broadcast"))
    dp.message.register(poll.msg_poll_reason, PollStates.waiting_reason, F.text)
    dp.message.register(
        admin.msg_broadcast_capture,
        AdminStates.waiting_broadcast,
        F.text | F.caption,
    )