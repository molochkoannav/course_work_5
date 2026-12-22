from datetime import time, timedelta
from unittest.mock import patch

from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import ValidationError as DjangoValidationError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIRequestFactory

from habits.models import Habit
from habits.serializers import HabitSerializer
from habits.tests.helpers import create_habit, create_user, habit_data


class HabitSerializerTests(TestCase):
    def setUp(self):
        self.user = create_user()
        self.factory = APIRequestFactory()

    def serializer_with_user(self, data, instance=None):
        request = self.factory.post("/habits/")
        request.user = self.user
        return HabitSerializer(
            instance=instance, data=data, context={"request": request}
        )

    def payload(self, **overrides):
        data = habit_data()
        data["time"] = data["time"].strftime("%H:%M:%S")
        data.update(overrides)
        return data

    def test_create_valid_habit(self):
        serializer = self.serializer_with_user(self.payload())
        self.assertTrue(serializer.is_valid(), serializer.errors)
        habit = serializer.save()
        self.assertEqual(habit.user, self.user)
        self.assertIsNotNone(habit.next_reminder)
        self.assertNotIn("user", serializer.data)
        self.assertEqual(Habit.objects.count(), 1)

    def test_validation_error_for_reward_and_connected_habit(self):
        pleasant = create_habit(self.user, a_pleasant_habit=True)
        serializer = self.serializer_with_user(
            self.payload(remuneration="Чай", connected_habit=pleasant.pk)
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("remuneration", serializer.errors)

    def test_validation_error_for_pleasant_habit_with_reward(self):
        serializer = self.serializer_with_user(
            self.payload(a_pleasant_habit=True, remuneration="Чай")
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("a_pleasant_habit", serializer.errors)

    def test_validation_error_for_time_to_complete(self):
        serializer = self.serializer_with_user(self.payload(time_to_complete=200))
        self.assertFalse(serializer.is_valid())
        self.assertIn("time_to_complete", serializer.errors)

    def test_missing_request_context_raises_key_error(self):
        serializer = HabitSerializer(data=self.payload())
        with self.assertRaises(KeyError):
            serializer.is_valid()

    def test_anonymous_user_context_reports_error(self):
        request = self.factory.post("/habits/")
        request.user = AnonymousUser()
        serializer = HabitSerializer(data=self.payload(), context={"request": request})
        with self.assertRaises(ValueError):
            serializer.is_valid()

    def test_non_field_django_validation_error(self):
        with patch.object(
            Habit, "full_clean", side_effect=DjangoValidationError(["Общая ошибка"])
        ):
            serializer = self.serializer_with_user(self.payload())
            self.assertFalse(serializer.is_valid())
        self.assertIn("non_field_errors", serializer.errors)
        self.assertEqual(serializer.errors["non_field_errors"], ["Общая ошибка"])

    def test_update_recomputes_reminder_when_time_changed(self):
        habit = create_habit(self.user, time=time(9, 0))
        old_reminder = habit.next_reminder
        serializer = self.serializer_with_user(
            self.payload(time="18:00:00"), instance=habit
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()
        habit.refresh_from_db()
        self.assertNotEqual(habit.next_reminder, old_reminder)

    def test_update_recomputes_reminder_when_period_changed(self):
        habit = create_habit(
            self.user,
            period=1,
            last_completed_at=timezone.now() - timedelta(days=1),
        )
        old_reminder = habit.next_reminder
        serializer = self.serializer_with_user(self.payload(period=3), instance=habit)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()
        habit.refresh_from_db()
        self.assertNotEqual(habit.next_reminder, old_reminder)

    def test_update_keeps_reminder_when_time_and_period_unchanged(self):
        habit = create_habit(self.user)
        old_reminder = habit.next_reminder
        serializer = self.serializer_with_user(
            self.payload(action="Новое действие"), instance=habit
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()
        habit.refresh_from_db()
        self.assertEqual(habit.next_reminder, old_reminder)
        self.assertEqual(habit.action, "Новое действие")

    def test_update_recomputes_reminder_when_missing(self):
        habit = create_habit(self.user)
        Habit.objects.filter(pk=habit.pk).update(next_reminder=None)
        habit.refresh_from_db()
        self.assertIsNone(habit.next_reminder)
        serializer = self.serializer_with_user(
            self.payload(public=True), instance=habit
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()
        habit.refresh_from_db()
        self.assertIsNotNone(habit.next_reminder)

    def test_read_only_fields_are_ignored(self):
        past = timezone.now()
        serializer = self.serializer_with_user(
            self.payload(
                id=999,
                next_reminder=past.isoformat(),
                last_completed_at=past.isoformat(),
                created_at=past.isoformat(),
                updated_at=past.isoformat(),
            )
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        habit = serializer.save()
        self.assertNotEqual(habit.pk, 999)
        self.assertNotEqual(habit.next_reminder, past)
        self.assertIsNone(habit.last_completed_at)
