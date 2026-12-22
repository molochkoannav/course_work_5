import html
import logging
import os

import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def send_telegram_message(chat_id: int, text: str) -> bool:
    """Отправляет сообщение в Telegram. Возвращает True при успехе."""
    token = getattr(settings, "TELEGRAM_BOT_TOKEN", "")
    if not token:
        logger.error("TELEGRAM_BOT_TOKEN не задан в настройках")
        return False
    if not chat_id:
        return False

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }

    proxy = os.getenv("TELEGRAM_PROXY") or os.getenv("HTTPS_PROXY")
    proxies = {"http": proxy, "https": proxy} if proxy else None

    try:
        response = requests.post(url, json=payload, timeout=10, proxies=proxies)
        response.raise_for_status()
        return True
    except requests.RequestException:
        logger.exception("Ошибка отправки в Telegram (chat_id=%s)", chat_id)
        return False


def format_habit_message(habit) -> str:
    """Формирует сообщение о привычке с экранированием HTML."""
    text = "<b>Напоминание!</b>\n\n"
    text += f"Действие: <b>{html.escape(habit.action)}</b>\n"
    text += f"Место: {html.escape(habit.place)}\n"
    text += f"Время: {habit.time.strftime('%H:%M')}\n"

    if habit.remuneration:
        text += f"Награда: {html.escape(habit.remuneration)}\n"
    if habit.connected_habit:
        text += f"Приятная привычка: {html.escape(habit.connected_habit.action)}\n"

    return text
