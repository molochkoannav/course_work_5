from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from habits.models import Habit
from habits.tests.helpers import create_habit, create_user
from telegram_bot.models import TelegramUser
from telegram_bot.tasks import send_habit_reminders


class SendHabitRemindersTests(TestCase):
    def setUp(self):
        self.user = create_user()
        self.now = timezone.now()
        self.due_time = self.now - timedelta(minutes=5)

    @patch("telegram_bot.tasks.send_telegram_message", return_value=True)
    def test_sends_due_reminder_and_advances_schedule(self, mock_send):
        habit = create_habit(self.user, period=2, next_reminder=self.due_time)
        TelegramUser.objects.create(user=self.user, chat_id=777)

        result = send_habit_reminders()

        self.assertEqual(result, "Processed: 1, Sent: 1")
        mock_send.assert_called_once()
        self.assertEqual(mock_send.call_args.args[0], 777)
        self.assertIn("Напоминание!", mock_send.call_args.args[1])
        habit.refresh_from_db()
        self.assertGreater(habit.next_reminder, self.now)

    @patch("telegram_bot.tasks.send_telegram_message", return_value=False)
    def test_failed_send_still_advances_schedule(self, mock_send):
        habit = create_habit(self.user, period=1, next_reminder=self.due_time)
        TelegramUser.objects.create(user=self.user, chat_id=777)

        result = send_habit_reminders()

        self.assertEqual(result, "Processed: 1, Sent: 0")
        mock_send.assert_called_once()
        habit.refresh_from_db()
        self.assertGreater(habit.next_reminder, self.now)

    @patch("telegram_bot.tasks.send_telegram_message")
    def test_habit_without_telegram_profile_is_processed_but_not_sent(self, mock_send):
        habit = create_habit(self.user, period=1, next_reminder=self.due_time)

        result = send_habit_reminders()

        self.assertEqual(result, "Processed: 1, Sent: 0")
        mock_send.assert_not_called()
        habit.refresh_from_db()
        self.assertGreater(habit.next_reminder, self.now)

    @patch("telegram_bot.tasks.send_telegram_message", side_effect=RuntimeError("boom"))
    def test_exception_in_send_is_handled(self, mock_send):
        habit = create_habit(self.user, period=1, next_reminder=self.due_time)
        TelegramUser.objects.create(user=self.user, chat_id=777)

        result = send_habit_reminders()

        self.assertEqual(result, "Processed: 1, Sent: 0")
        mock_send.assert_called_once()
        habit.refresh_from_db()
        self.assertGreater(habit.next_reminder, self.now)

    @patch("telegram_bot.tasks.send_telegram_message", return_value=True)
    def test_overdue_habit_advances_multiple_periods(self, mock_send):
        old_time = self.now - timedelta(days=5, hours=1)
        habit = create_habit(self.user, period=1, next_reminder=old_time)
        TelegramUser.objects.create(user=self.user, chat_id=777)

        result = send_habit_reminders()

        self.assertEqual(result, "Processed: 1, Sent: 1")
        habit.refresh_from_db()
        self.assertGreater(habit.next_reminder, self.now)
        self.assertLessEqual(habit.next_reminder, self.now + timedelta(days=1))

    @patch("telegram_bot.tasks.send_telegram_message", return_value=True)
    def test_future_and_unscheduled_habits_are_ignored(self, mock_send):
        create_habit(self.user, next_reminder=self.now + timedelta(days=1))
        unscheduled = create_habit(self.user)
        Habit.objects.filter(pk=unscheduled.pk).update(next_reminder=None)
        unscheduled.refresh_from_db()

        result = send_habit_reminders()

        self.assertEqual(result, "Processed: 0, Sent: 0")
        mock_send.assert_not_called()
