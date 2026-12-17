from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.keyboards.callbacks import POLL_EDIT, POLL_HERE, POLL_LATE, POLL_NO


def poll_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ На паре", callback_data=POLL_HERE),
                InlineKeyboardButton(text="🕐 Опаздываю", callback_data=POLL_LATE),
            ],
            [
                InlineKeyboardButton(text="❌ Не приду", callback_data=POLL_NO),
            ],
        ]
    )


def poll_answered_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Изменить ответ", callback_data=POLL_EDIT)],
        ]
    )