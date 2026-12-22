import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from habits.models import Habit

from .models import TelegramUser
from .services import format_habit_message, send_telegram_message

logger = logging.getLogger(__name__)


@shared_task
def send_habit_reminders():
    """Отправляет напоминания по привычкам, у которых наступил next_reminder."""
    now = timezone.now()

    due_habits = (
        Habit.objects.filter(next_reminder__lte=now)
        .select_related("user__telegram_profile", "connected_habit")
        .order_by("next_reminder")
    )

    processed = 0
    sent = 0

    for habit in due_habits:
        processed += 1

        try:
            telegram_profile = habit.user.telegram_profile
        except TelegramUser.DoesNotExist:
            telegram_profile = None

        if telegram_profile is not None:
            try:
                message = format_habit_message(habit)
                if send_telegram_message(telegram_profile.chat_id, message):
                    sent += 1
                    logger.info(
                        "Напоминание отправлено: %s (user_id=%s)",
                        habit.name_habit,
                        habit.user_id,  # type: ignore
                    )
            except Exception:
                logger.exception(
                    "Не удалось отправить напоминание по привычке id=%s", habit.pk
                )

        next_reminder = habit.next_reminder or now
        while next_reminder <= now:
            next_reminder += timedelta(days=habit.period)

        habit.next_reminder = next_reminder
        habit.save(update_fields=["next_reminder"], skip_clean=True)

    return f"Processed: {processed}, Sent: {sent}"
