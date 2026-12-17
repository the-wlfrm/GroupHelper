from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.keyboards.callbacks import (
    ADMIN_ARCHIVE_DAY,
    ADMIN_ARCHIVE_LIST,
    ADMIN_TODAY,
)


def today_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="🔄 Обновить", callback_data=ADMIN_TODAY),
                InlineKeyboardButton(text="📦 Архив", callback_data=ADMIN_ARCHIVE_LIST),
            ]
        ]
    )


def archive_list_keyboard(dates: list[str]) -> InlineKeyboardMarkup:
    rows = []
    for i in range(0, len(dates), 2):
        chunk = dates[i : i + 2]
        rows.append(
            [
                InlineKeyboardButton(
                    text=d,
                    callback_data=ADMIN_ARCHIVE_DAY.format(date=d),
                )
                for d in chunk
            ]
        )
    rows.append([InlineKeyboardButton(text="⬅️ Назад к сегодня", callback_data=ADMIN_TODAY)])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def archive_day_keyboard(prev_date: str | None = None, next_date: str | None = None) -> InlineKeyboardMarkup:
    row = []
    if prev_date:
        row.append(
            InlineKeyboardButton(
                text=f"⬅️ {prev_date}",
                callback_data=ADMIN_ARCHIVE_DAY.format(date=prev_date),
            )
        )
    if next_date:
        row.append(
            InlineKeyboardButton(
                text=f"{next_date} ➡️",
                callback_data=ADMIN_ARCHIVE_DAY.format(date=next_date),
            )
        )
    rows = [row] if row else []
    rows.append([InlineKeyboardButton(text="📦 К списку дат", callback_data=ADMIN_ARCHIVE_LIST)])
    return InlineKeyboardMarkup(inline_keyboard=rows)