
import html
import os
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import django  # noqa: E402

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "habits_tracker.settings")
django.setup()

import telebot  # type: ignore # noqa: E402
from django.conf import settings  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.core.exceptions import ValidationError  # noqa: E402
from django.utils import timezone  # noqa: E402
from rest_framework_simplejwt.exceptions import TokenError  # noqa: E402
from rest_framework_simplejwt.tokens import AccessToken  # noqa: E402

from habits.models import Habit  # noqa: E402
from telegram_bot.models import TelegramUser  # noqa: E402

User = get_user_model()

TOKEN = getattr(settings, "TELEGRAM_BOT_TOKEN", "")
if not TOKEN:
    raise SystemExit("TELEGRAM_BOT_TOKEN не задан. Добавьте его в .env")

bot = telebot.TeleBot(TOKEN, parse_mode="HTML")

HELP = (
    "<b>Трекер привычек</b>\n\n"
    "/start — начало работы\n"
    "/bind &lt;access_token&gt; — привязать аккаунт\n"
    "/habits — мои привычки\n"
    "/add Название | Место | 20:30 | Действие — добавить\n"
    "/done &lt;id&gt; — отметить выполнение\n"
    "/del &lt;id&gt; — удалить привычку\n"
    "/unbind — отвязать аккаунт\n"
    "/help — помощь"
)


def get_profile(message):
    return (
        TelegramUser.objects.filter(chat_id=message.chat.id)
        .select_related("user")
        .first()
    )


def need_bind(message):
    if get_profile(message) is None:
        bot.reply_to(message, "Сначала привяжите аккаунт: /bind <access_token>")
        return True
    return False


@bot.message_handler(commands=["start"])
def cmd_start(message):
    profile = get_profile(message)
    if profile:
        bot.reply_to(
            message,
            f"С возвращением, {html.escape(profile.user.email)}!\n\n" + HELP,
        )
    else:
        bot.reply_to(
            message,
            "Привет! Я бот трекера привычек.\n\n"
            "Чтобы привязать аккаунт:\n"
            "1. Получите access-токен: POST /users/login/ (email + password).\n"
            "2. Отправьте команду:\n"
            "<code>/bind ВАШ_ACCESS_ТОКЕН</code>\n\n"
            "Токен живёт 60 минут.",
        )


@bot.message_handler(commands=["help"])
def cmd_help(message):
    bot.reply_to(message, HELP)


@bot.message_handler(commands=["bind"])
def cmd_bind(message):
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        bot.reply_to(message, "Использование: <code>/bind access_token</code>")
        return

    raw = parts[1].strip()
    try:
        payload = AccessToken(raw)
        user = User.objects.get(pk=payload["user_id"])
    except (TokenError, KeyError, User.DoesNotExist):
        bot.reply_to(
            message,
            "Не удалось принять токен: он недействителен или истёк.\n"
            "Получите новый access-токен и повторите.",
        )
        return

    TelegramUser.objects.filter(chat_id=message.chat.id).exclude(user=user).delete()
    TelegramUser.objects.update_or_create(
        user=user,
        defaults={
            "chat_id": message.chat.id,
            "username": message.from_user.username or "",
        },
    )
    bot.reply_to(message, f"Готово! Аккаунт {html.escape(user.email)} привязан.")


@bot.message_handler(commands=["unbind"])
def cmd_unbind(message):
    deleted, _ = TelegramUser.objects.filter(chat_id=message.chat.id).delete()
    if deleted:
        bot.reply_to(message, "Аккаунт отвязан.")
    else:
        bot.reply_to(message, "Этот чат ещё не привязан.")


@bot.message_handler(commands=["habits"])
def cmd_habits(message):
    if need_bind(message):
        return
    profile = get_profile(message)

    habits = list(Habit.objects.filter(user=profile.user).order_by("time", "pk")) # type: ignore
    if not habits:
        bot.reply_to(message, "У вас пока нет привычек. Добавьте: /add")
        return

    lines = ["<b>Ваши привычки:</b>", ""]
    for habit in habits:
        lines.append(
            f"#{habit.pk} <b>{html.escape(habit.name_habit)}</b>\n"
            f"   {habit.time.strftime('%H:%M')} · {html.escape(habit.place)}\n"
            f"   {html.escape(habit.action)}"
        )
    text = "\n".join(lines)
    if len(text) > 4000:
        text = text[:4000] + "\n…"
    bot.reply_to(message, text)


@bot.message_handler(commands=["add"])
def cmd_add(message):
    if need_bind(message):
        return
    profile = get_profile(message)

    parts = message.text.split(maxsplit=1)
    fields = [p.strip() for p in parts[1].split("|")] if len(parts) > 1 else []
    if len(fields) < 4 or not all(fields[:4]):
        bot.reply_to(
            message,
            "Формат:\n<code>/add Название | Место | 20:30 | Действие</code>",
        )
        return

    name, place, time_str, action = fields[:4]
    try:
        habit_time = datetime.strptime(time_str, "%H:%M").time()
    except ValueError:
        bot.reply_to(message, "Время должно быть в формате ЧЧ:ММ, например 20:30.")
        return

    habit = Habit(
        user=profile.user, # type: ignore
        name_habit=name,
        place=place,
        time=habit_time,
        action=action,
        period=1,
        time_to_complete=60,
    )
    try:
        habit.save()
    except ValidationError as exc:
        bot.reply_to(message, "Не удалось создать: " + "; ".join(exc.messages))
        return

    when = timezone.localtime(habit.next_reminder).strftime("%d.%m.%Y %H:%M")
    bot.reply_to(
        message,
        f"Добавлено #{habit.pk}: <b>{html.escape(habit.name_habit)}</b>\n"
        f"Первое напоминание: {when}",
    )


@bot.message_handler(commands=["done"])
def cmd_done(message):
    if need_bind(message):
        return
    profile = get_profile(message)

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip().isdigit():
        bot.reply_to(
            message,
            "Использование: <code>/done ID</code>\nID смотрите в /habits",
        )
        return

    habit = Habit.objects.filter(pk=int(parts[1]), user=profile.user).first() # type: ignore
    if habit is None:
        bot.reply_to(message, "Привычка с таким ID не найдена.")
        return

    habit.mark_completed()
    when = (
        timezone.localtime(habit.next_reminder).strftime("%d.%m.%Y %H:%M")
        if habit.next_reminder
        else "—"
    )
    bot.reply_to(
        message,
        f"Отмечено: <b>{html.escape(habit.name_habit)}</b>\n"
        f"Следующее напоминание: {when}",
    )


@bot.message_handler(commands=["del"])
def cmd_del(message):
    if need_bind(message):
        return
    profile = get_profile(message)

    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip().isdigit():
        bot.reply_to(message, "Использование: <code>/del ID</code>")
        return

    habit = Habit.objects.filter(pk=int(parts[1]), user=profile.user).first() # type: ignore
    if habit is None:
        bot.reply_to(message, "Привычка с таким ID не найдена.")
        return

    name = habit.name_habit
    habit.delete()
    bot.reply_to(message, f"Удалено: <b>{html.escape(name)}</b>")


@bot.message_handler(func=lambda message: True)
def cmd_unknown(message):
    bot.reply_to(message, "Не понял команду. Список команд: /help")


def main():
    proxy = os.getenv("TELEGRAM_PROXY")
    if proxy:
        telebot.apihelper.proxy = {"http": proxy, "https": proxy}
    print("Telegram-бот запущен (long polling). Ctrl+C для остановки.")
    bot.infinity_polling(skip_pending=True, timeout=30)


if __name__ == "__main__":
    main()