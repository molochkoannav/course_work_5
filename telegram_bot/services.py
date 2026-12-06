import logging
import requests
from django.conf import settings

logger = logging.getLogger(__name__)

def send_telegram_message(chat_id: int, text: str) -> bool:
    """Отправляет сообщение в Telegram. Возвращает True при успехе."""
    if not settings.TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN не задан в настройках!")
        return False
    if not chat_id:
        return False

    url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML"
    }
    
    try:
        response = requests.post(url, json=payload, timeout=10)
        response.raise_for_status()
        return True
    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка отправки в Telegram (chat_id={chat_id}): {e}")
        return False

def format_habit_message(habit) -> str:
    """Формирует красивое сообщение о привычке."""
    text = f"<b>Напоминание!</b>\n\n"
    text += f"Действие: <b>{habit.action}</b>\n"
    text += f"Место: {habit.place}\n"
    text += f"Время: {habit.time.strftime('%H:%M')}\n"
    
    if habit.remuneration:
        text += f"Награда: {habit.remuneration}\n"
    if habit.connected_habit:
        text += f"Приятная привычка: {habit.connected_habit.action}\n"
        
    return text
