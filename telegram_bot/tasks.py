import logging
from datetime import timedelta
from celery import shared_task
from django.utils import timezone
from habits.models import Habit
from .models import TelegramUser
from .services import send_telegram_message, format_habit_message

logger = logging.getLogger(__name__)

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_habit_reminders(self):
    """Ищет привычки, которым пора напомнить, и отправляет их в TG."""
    now = timezone.now()

    due_habits = Habit.objects.filter(next_reminder__lte=now).select_related('user', 'connected_habit')
    
    processed = 0
    sent = 0

    for habit in due_habits:
        processed += 1
        
        # 1. Ищем привязку Telegram. Если нет — просто пропускаем
        try:
            tg_profile = TelegramUser.objects.get(user=habit.user)
            chat_id = tg_profile.chat_id
        except TelegramUser.DoesNotExist:
            chat_id = None

        # 2. Отправляем, если есть chat_id
        if chat_id:
            text = format_habit_message(habit)
            if send_telegram_message(chat_id, text):
                sent += 1
                logger.info(f"Отправлено напоминание: {habit.name_habit} для {habit.user}")
        
        # 3. Сдвигаем next_reminder ВСЕГДА (даже если отправка не удалась или нет chat_id),
        # чтобы задача не зацикливалась на одной и той же привычке каждую минуту.
        # Учитываем периодичность (period).
        habit.next_reminder = habit.next_remSinder + timedelta(days=habit.period)  # type: ignore
        habit.save(update_fields=["next_reminder"])

    return f"Processed: {processed}, Sent: {sent}"