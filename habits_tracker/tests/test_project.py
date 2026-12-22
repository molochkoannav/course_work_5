import importlib
import sys
from unittest.mock import patch

from django.contrib import admin
from django.test import SimpleTestCase
from django.urls import reverse

from habits.models import Habit
from telegram_bot.models import TelegramUser
from users.models import CustomUser


class ProjectConfigurationTests(SimpleTestCase):
    def test_wsgi_and_asgi_expose_application(self):
        wsgi = importlib.import_module("habits_tracker.wsgi")
        asgi = importlib.import_module("habits_tracker.asgi")
        self.assertIsNotNone(wsgi.application)
        self.assertIsNotNone(asgi.application)

    def test_celery_app_configured(self):
        from habits_tracker.celery import app

        self.assertEqual(app.main, "habits_tracker")
        self.assertIn("send-habit-reminders-every-minute", app.conf.beat_schedule)

    def test_manage_module_main(self):
        manage = importlib.import_module("manage")
        with (
            patch.object(sys, "argv", ["manage.py", "check"]),
            patch("django.core.management.execute_from_command_line") as mock_execute,
        ):
            manage.main()
        mock_execute.assert_called_once_with(["manage.py", "check"])

    def test_admin_registry(self):
        self.assertIn(Habit, admin.site._registry)
        self.assertIn(CustomUser, admin.site._registry)
        self.assertIn(TelegramUser, admin.site._registry)

    def test_api_documentation_endpoints(self):
        for name in ("schema", "swagger-ui", "redoc"):
            with self.subTest(endpoint=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
