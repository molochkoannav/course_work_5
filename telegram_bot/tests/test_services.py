from datetime import time
from unittest.mock import MagicMock, patch

import requests
from django.test import TestCase, override_settings

from habits.tests.helpers import create_habit, create_user
from telegram_bot.services import format_habit_message, send_telegram_message


class SendTelegramMessageTests(TestCase):
    @override_settings(TELEGRAM_BOT_TOKEN="")
    def test_missing_token_returns_false(self):
        self.assertFalse(send_telegram_message(123, "Привет"))

    @override_settings(TELEGRAM_BOT_TOKEN="test-token")
    def test_missing_chat_id_returns_false(self):
        self.assertFalse(send_telegram_message(0, "Привет"))

    @override_settings(TELEGRAM_BOT_TOKEN="test-token")
    @patch("telegram_bot.services.requests.post")
    def test_sends_message_successfully(self, mock_post):
        mock_post.return_value = MagicMock()
        self.assertTrue(send_telegram_message(123, "Привет"))
        mock_post.assert_called_once_with(
            "https://api.telegram.org/bottest-token/sendMessage",
            json={"chat_id": 123, "text": "Привет", "parse_mode": "HTML"},
            timeout=10,
            proxies=None,
        )

    @override_settings(TELEGRAM_BOT_TOKEN="test-token")
    @patch.dict("os.environ", {"TELEGRAM_PROXY": "http://127.0.0.1:8080"})
    @patch("telegram_bot.services.requests.post")
    def test_uses_proxy_from_env(self, mock_post):
        mock_post.return_value = MagicMock()
        self.assertTrue(send_telegram_message(123, "Привет"))
        self.assertEqual(
            mock_post.call_args.kwargs["proxies"],
            {"http": "http://127.0.0.1:8080", "https": "http://127.0.0.1:8080"},
        )

    @override_settings(TELEGRAM_BOT_TOKEN="test-token")
    @patch(
        "telegram_bot.services.requests.post",
        side_effect=requests.RequestException("boom"),
    )
    def test_request_exception_returns_false(self, _mock_post):
        self.assertFalse(send_telegram_message(123, "Привет"))


class FormatHabitMessageTests(TestCase):
    def setUp(self):
        self.user = create_user()

    def test_minimal_message_escapes_html(self):
        habit = create_habit(
            self.user,
            action="Читать <книгу>",
            place="Дом & парк",
            time=time(20, 30),
        )
        text = format_habit_message(habit)
        self.assertIn("<b>Напоминание!</b>", text)
        self.assertIn("Действие: <b>Читать &lt;книгу&gt;</b>", text)
        self.assertIn("Место: Дом &amp; парк", text)
        self.assertIn("Время: 20:30", text)
        self.assertNotIn("Награда:", text)
        self.assertNotIn("Приятная привычка:", text)

    def test_message_with_remuneration(self):
        habit = create_habit(self.user, remuneration="Чай & печенье")
        text = format_habit_message(habit)
        self.assertIn("Награда: Чай &amp; печенье", text)
        self.assertNotIn("Приятная привычка:", text)

    def test_message_with_connected_habit(self):
        pleasant = create_habit(
            self.user, action="Музыка <классика>", a_pleasant_habit=True
        )
        habit = create_habit(self.user, connected_habit=pleasant)
        text = format_habit_message(habit)
        self.assertIn("Приятная привычка: Музыка &lt;классика&gt;", text)
        self.assertNotIn("Награда:", text)
