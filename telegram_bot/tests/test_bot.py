import importlib.util
import os
import sys
import types
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.test import TestCase

from habits.models import Habit
from habits.tests.helpers import create_habit, create_user
from telegram_bot.models import TelegramUser

BOT_PATH = Path(__file__).resolve().parent.parent / "bot.py"


class FakeTeleBot:
    def __init__(self, token, **kwargs):
        self.token = token
        self.kwargs = kwargs
        self.replies = []
        self.polling_kwargs = None

    def message_handler(self, *args, **kwargs):
        return lambda func: func

    def reply_to(self, message, text):
        self.replies.append(text)

    def infinity_polling(self, **kwargs):
        self.polling_kwargs = kwargs


def fake_telebot_module():
    module = types.ModuleType("telebot")
    module.TeleBot = FakeTeleBot
    module.apihelper = types.SimpleNamespace(proxy=None)
    return module


def load_bot_module(token="test-token"):
    spec = importlib.util.spec_from_file_location("telegram_bot_bot_test", BOT_PATH)
    module = importlib.util.module_from_spec(spec)
    with (
        patch.dict(sys.modules, {"telebot": fake_telebot_module()}),
        patch.object(settings, "TELEGRAM_BOT_TOKEN", token),
    ):
        spec.loader.exec_module(module)
    return module


def make_message(text, chat_id=12345, username="tguser"):
    return types.SimpleNamespace(
        text=text,
        chat=types.SimpleNamespace(id=chat_id),
        from_user=types.SimpleNamespace(username=username),
    )


class BotModuleTests(TestCase):
    def test_missing_token_raises_system_exit(self):
        spec = importlib.util.spec_from_file_location("telegram_bot_bot_exit", BOT_PATH)
        module = importlib.util.module_from_spec(spec)
        with (
            patch.dict(sys.modules, {"telebot": fake_telebot_module()}),
            patch.object(settings, "TELEGRAM_BOT_TOKEN", ""),
            self.assertRaises(SystemExit),
        ):
            spec.loader.exec_module(module)

    def test_main_sets_proxy_and_starts_polling(self):
        fake_telebot = fake_telebot_module()
        with patch.dict(sys.modules, {"telebot": fake_telebot}):
            module = load_bot_module()
            with patch.dict("os.environ", {"TELEGRAM_PROXY": "http://127.0.0.1:8080"}):
                module.main()
        self.assertEqual(
            module.telebot.apihelper.proxy,
            {"http": "http://127.0.0.1:8080", "https": "http://127.0.0.1:8080"},
        )
        self.assertEqual(
            module.bot.polling_kwargs, {"skip_pending": True, "timeout": 30}
        )

    def test_main_without_proxy(self):
        with patch.dict(sys.modules, {"telebot": fake_telebot_module()}):
            module = load_bot_module()
            with patch.dict("os.environ", {}, clear=False):
                os.environ.pop("TELEGRAM_PROXY", None)
                module.main()
        self.assertIsNone(module.telebot.apihelper.proxy)
        self.assertEqual(
            module.bot.polling_kwargs, {"skip_pending": True, "timeout": 30}
        )


class BotCommandsTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.module = load_bot_module()
        cls.bot = cls.module.bot

    def setUp(self):
        self.bot.replies.clear()
        self.user = create_user()
        self.profile = TelegramUser.objects.create(user=self.user, chat_id=12345)
        self.chat_id = 12345

    def last_reply(self):
        return self.bot.replies[-1]

    def test_get_profile_and_need_bind(self):
        bound = make_message("/habits", chat_id=self.chat_id)
        unbound = make_message("/habits", chat_id=99999)
        self.assertEqual(self.module.get_profile(bound), self.profile)
        self.assertIsNone(self.module.get_profile(unbound))
        self.assertFalse(self.module.need_bind(bound))
        self.assertTrue(self.module.need_bind(unbound))
        self.assertIn("привяжите аккаунт", self.last_reply())

    def test_cmd_start_for_bound_and_unbound(self):
        self.module.cmd_start(make_message("/start", chat_id=self.chat_id))
        self.assertIn("С возвращением, user@example.com!", self.last_reply())

        self.module.cmd_start(make_message("/start", chat_id=99999))
        self.assertIn("Привет! Я бот трекера привычек.", self.last_reply())

    def test_cmd_help(self):
        self.module.cmd_help(make_message("/help"))
        self.assertIn("/bind", self.last_reply())
        self.assertIn("/del", self.last_reply())

    def test_cmd_bind_usage_and_invalid_token(self):
        self.module.cmd_bind(make_message("/bind"))
        self.assertIn("Использование", self.last_reply())

        self.module.cmd_bind(make_message("/bind invalid.token.value"))
        self.assertIn("Не удалось принять токен", self.last_reply())

        with patch.object(self.module, "AccessToken", return_value={"user_id": -1}):
            self.module.cmd_bind(make_message("/bind fake.jwt.token"))
        self.assertIn("Не удалось принять токен", self.last_reply())

    def test_cmd_bind_valid_token_and_rebinding(self):
        token = str(self.module.AccessToken.for_user(self.user))
        TelegramUser.objects.all().delete()

        self.module.cmd_bind(make_message(f"/bind {token}"))
        self.assertIn("Готово! Аккаунт user@example.com привязан.", self.last_reply())
        self.assertEqual(TelegramUser.objects.get(user=self.user).chat_id, self.chat_id)

        other = create_user("other@example.com")
        other_token = str(self.module.AccessToken.for_user(other))
        self.module.cmd_bind(make_message(f"/bind {other_token}", chat_id=55555))
        self.assertEqual(TelegramUser.objects.get(user=other).chat_id, 55555)

        self.module.cmd_bind(make_message(f"/bind {token}", chat_id=55555))
        self.assertFalse(TelegramUser.objects.filter(user=other).exists())
        self.assertEqual(TelegramUser.objects.get(user=self.user).chat_id, 55555)

    def test_cmd_unbind(self):
        self.module.cmd_unbind(make_message("/unbind", chat_id=self.chat_id))
        self.assertEqual(self.last_reply(), "Аккаунт отвязан.")
        self.assertFalse(TelegramUser.objects.exists())

        self.module.cmd_unbind(make_message("/unbind", chat_id=self.chat_id))
        self.assertEqual(self.last_reply(), "Этот чат ещё не привязан.")

    def test_cmd_habits_unbound_and_empty(self):
        self.module.cmd_habits(make_message("/habits", chat_id=99999))
        self.assertIn("привяжите аккаунт", self.last_reply())

        Habit.objects.all().delete()
        self.module.cmd_habits(make_message("/habits", chat_id=self.chat_id))
        self.assertEqual(self.last_reply(), "У вас пока нет привычек. Добавьте: /add")

    def test_cmd_habits_lists_and_truncates(self):
        habit = create_habit(self.user, name_habit="Прогулка")
        self.module.cmd_habits(make_message("/habits", chat_id=self.chat_id))
        self.assertIn(f"#{habit.pk} <b>Прогулка</b>", self.last_reply())

        for i in range(20):
            create_habit(
                self.user,
                name_habit=f"Прогулка {i} " + "Х" * 80,
                place="Место " + "У" * 90,
                action="Действие " + "Д" * 90,
            )
        self.module.cmd_habits(make_message("/habits", chat_id=self.chat_id))
        self.assertTrue(self.last_reply().endswith("\n…"))
        self.assertLessEqual(len(self.last_reply()), 4002)

    def test_cmd_add(self):
        self.module.cmd_add(make_message("/add", chat_id=99999))
        self.assertIn("привяжите аккаунт", self.last_reply())

        self.module.cmd_add(make_message("/add", chat_id=self.chat_id))
        self.assertIn("Формат:", self.last_reply())

        self.module.cmd_add(
            make_message("/add Name | Place | 25:00 | Action", chat_id=self.chat_id)
        )
        self.assertIn("Время должно быть в формате", self.last_reply())

        self.module.cmd_add(
            make_message(
                f"/add {'X' * 120} | Place | 20:30 | Action", chat_id=self.chat_id
            )
        )
        self.assertIn("Не удалось создать:", self.last_reply())

        self.module.cmd_add(
            make_message("/add Прогулка | Парк | 20:30 | Ходить", chat_id=self.chat_id)
        )
        self.assertIn("Добавлено #", self.last_reply())
        habit = Habit.objects.get(user=self.user, name_habit="Прогулка")
        self.assertEqual(habit.place, "Парк")
        self.assertEqual(habit.period, 1)
        self.assertEqual(habit.time_to_complete, 60)
        self.assertIn("Первое напоминание:", self.last_reply())

    def test_cmd_done(self):
        self.module.cmd_done(make_message("/done 1", chat_id=99999))
        self.assertIn("привяжите аккаунт", self.last_reply())

        self.module.cmd_done(make_message("/done abc", chat_id=self.chat_id))
        self.assertIn("Использование:", self.last_reply())

        self.module.cmd_done(make_message("/done 999999", chat_id=self.chat_id))
        self.assertEqual(self.last_reply(), "Привычка с таким ID не найдена.")

        habit = create_habit(self.user, name_habit="Прогулка")
        self.module.cmd_done(make_message(f"/done {habit.pk}", chat_id=self.chat_id))
        self.assertIn("Отмечено: <b>Прогулка</b>", self.last_reply())
        habit.refresh_from_db()
        self.assertIsNotNone(habit.last_completed_at)
        self.assertIsNotNone(habit.next_reminder)

    def test_cmd_del(self):
        self.module.cmd_del(make_message("/del 1", chat_id=99999))
        self.assertIn("привяжите аккаунт", self.last_reply())

        self.module.cmd_del(make_message("/del abc", chat_id=self.chat_id))
        self.assertEqual(self.last_reply(), "Использование: <code>/del ID</code>")

        self.module.cmd_del(make_message("/del 999999", chat_id=self.chat_id))
        self.assertEqual(self.last_reply(), "Привычка с таким ID не найдена.")

        habit = create_habit(self.user, name_habit="Прогулка")
        self.module.cmd_del(make_message(f"/del {habit.pk}", chat_id=self.chat_id))
        self.assertEqual(self.last_reply(), "Удалено: <b>Прогулка</b>")
        self.assertFalse(Habit.objects.filter(pk=habit.pk).exists())

    def test_cmd_unknown(self):
        self.module.cmd_unknown(make_message("привет", chat_id=self.chat_id))
        self.assertIn("Не понял команду", self.last_reply())
