from django.contrib import admin
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient, APITestCase

from habits.tests.helpers import create_user
from telegram_bot.admin import TelegramUserAdmin
from telegram_bot.models import TelegramUser
from telegram_bot.serializers import TelegramUserSerializer


class TelegramUserModelTests(TestCase):
    def setUp(self):
        self.user = create_user()

    def test_str_and_meta(self):
        profile = TelegramUser.objects.create(user=self.user, chat_id=12345)
        self.assertEqual(str(profile), "user@example.com — 12345")
        self.assertEqual(TelegramUser._meta.verbose_name, "Telegram пользователь")
        self.assertEqual(
            TelegramUser._meta.verbose_name_plural, "Telegram пользователи"
        )
        self.assertEqual(profile.username, None)

    def test_admin_registered(self):
        self.assertIsInstance(admin.site._registry[TelegramUser], TelegramUserAdmin)
        self.assertIn("chat_id", TelegramUserAdmin.list_display)
        self.assertIn("user__email", TelegramUserAdmin.search_fields)


class TelegramUserSerializerTests(TestCase):
    def test_valid_data(self):
        serializer = TelegramUserSerializer(data={"chat_id": 555, "username": "tguser"})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["chat_id"], 555)

    def test_missing_chat_id(self):
        serializer = TelegramUserSerializer(data={"username": "tguser"})
        self.assertFalse(serializer.is_valid())
        self.assertIn("chat_id", serializer.errors)


class BindTelegramViewTests(APITestCase):
    def setUp(self):
        self.user = create_user()
        self.url = reverse("bind-telegram")
        self.client = APIClient()

    def test_authentication_required(self):
        response = self.client.post(self.url, {"chat_id": 100}, format="json")
        self.assertEqual(response.status_code, 401)

    def test_bind_creates_profile(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(
            self.url, {"chat_id": 100, "username": "tguser"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"status": "ok", "chat_id": 100})
        profile = TelegramUser.objects.get(user=self.user)
        self.assertEqual(profile.chat_id, 100)
        self.assertEqual(profile.username, "tguser")

    def test_rebind_updates_existing_profile(self):
        self.client.force_authenticate(self.user)
        self.client.post(self.url, {"chat_id": 100}, format="json")
        response = self.client.post(
            self.url, {"chat_id": 200, "username": "new"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(TelegramUser.objects.filter(user=self.user).count(), 1)
        self.assertEqual(TelegramUser.objects.get(user=self.user).chat_id, 200)

    def test_invalid_payload_returns_400(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(self.url, {"username": "tguser"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("chat_id", response.data)
