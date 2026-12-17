import os
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv()

CHAT_ID = int(os.environ["CHAT_ID"])
GENERAL_IDS = set(map(int, os.getenv("GENERAL_IDS", "").split(",") if os.getenv("GENERAL_IDS") else []))
HELPERS_TO_DAY = 2
TIMEZONE = ZoneInfo("Europe/Moscow")

HELP_TEXT = """🤖 <b>Команды бота:</b>\n
🗂️ <b>Информация:</b>
/stats - статистика дежурств
/omissions - статистика отсутствующих
/schedule - дежурные на след.день
/help - это сообщение

▶️ <b>Контроль:</b>
/absent - указать отсутствующих
/replace - команды для замены
/pause - приостановить назначения
/resume - возобновить назначения
/skip - пропустить нынешний день
"""