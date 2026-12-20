import asyncio
import logging

from aiogram import Bot
from aiogram.exceptions import TelegramRetryAfter

from app.storage.json_storage import load_helpers_list

log = logging.getLogger(__name__)

async def broadcast_message(bot: Bot, text: str, sender_id: int | None) -> dict:
    helpers = load_helpers_list()
    sent = 0
    failed = 0

    for h in helpers:
        uid = h["user_id"]
        if not uid:
            continue
        if uid == sender_id:
            continue

        try:
            await bot.send_message(chat_id=int(uid), text=text)
            sent += 1
        except TelegramRetryAfter as e:
            log.warning(f"broadcast_message: limit message {e.retry_after}")
            await asyncio.sleep(e.retry_after)
            try:
                await bot.send_message(chat_id=int(uid), text=text)
                sent += 1
            except Exception as e2:
                log.warning(f"broadcast to {uid} failed: {e2}")
                failed += 1
        except Exception as e:
            log.warning(f"broadcast to {uid} failed: {e}")
            failed += 1
        await asyncio.sleep(0.05)

    return {"sent": sent, "failed": failed}
