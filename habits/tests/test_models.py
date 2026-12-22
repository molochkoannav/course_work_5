from datetime import datetime, time, timedelta
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone as dj_timezone

from habits.models import Habit
from habits.tests.helpers import create_habit, create_user, habit_data

real_localtime = dj_timezone.localtime


def fixed_local_now():
    tz = dj_timezone.get_current_timezone()
    return dj_timezone.make_aware(datetime(2026, 6, 15, 13, 0), tz)


def fake_localtime(value=None):
    if value is None:
        return fixed_local_now()
    return real_localtime(value)


class HabitCleanTests(TestCase):
    def setUp(self):
        self.user = create_user()
        self.other_user = create_user("other@example.com")
        self.pleasant = create_habit(
            self.user, name_habit="Приятная", a_pleasant_habit=True
        )
        self.other_pleasant = create_habit(
            self.other_user, name_habit="Чужая приятная", a_pleasant_habit=True
        )
        self.non_pleasant = create_habit(self.user, name_habit="Обычная")

    def make_habit(self, **overrides):
        return Habit(user=self.user, **habit_data(**overrides))

    def test_str(self):
        habit = self.make_habit(action="Читать", place="В парке", time=time(20, 30))
        self.assertEqual(str(habit), "Читать @ 20:30:00 — В парке")

    def test_valid_habits_pass_clean(self):
        self.make_habit(remuneration="Чай").full_clean()
        self.make_habit(connected_habit=self.pleasant).full_clean()
        self.make_habit(a_pleasant_habit=True).full_clean()

    def test_remuneration_and_connected_habit_conflict(self):
        habit = self.make_habit(remuneration="Чай", connected_habit=self.pleasant)
        with self.assertRaises(ValidationError) as ctx:
            habit.clean()
        self.assertIn("remuneration", ctx.exception.message_dict)

    def test_time_to_complete_bounds(self):
        for bad_value in (0, 121):
            with self.subTest(value=bad_value):
                habit = self.make_habit(time_to_complete=bad_value)
                with self.assertRaises(ValidationError) as ctx:
                    habit.clean()
                self.assertIn("time_to_complete", ctx.exception.message_dict)

    def test_connected_habit_must_be_pleasant(self):
        habit = self.make_habit(connected_habit=self.non_pleasant)
        with self.assertRaises(ValidationError) as ctx:
            habit.clean()
        self.assertIn("connected_habit", ctx.exception.message_dict)

    def test_pleasant_habit_cannot_have_reward_or_link(self):
        for overrides in (
            {"a_pleasant_habit": True, "remuneration": "Чай"},
            {"a_pleasant_habit": True, "connected_habit": self.pleasant},
        ):
            with self.subTest(**overrides):
                habit = self.make_habit(**overrides)
                with self.assertRaises(ValidationError) as ctx:
                    habit.clean()
                self.assertIn("a_pleasant_habit", ctx.exception.message_dict)

    def test_period_bounds(self):
        for bad_value in (0, 8):
            with self.subTest(value=bad_value):
                habit = self.make_habit(period=bad_value)
                with self.assertRaises(ValidationError) as ctx:
                    habit.clean()
                self.assertIn("period", ctx.exception.message_dict)

    def test_self_reference_is_forbidden(self):
        habit = self.make_habit()
        habit.pk = 100500
        habit.connected_habit = habit
        with self.assertRaises(ValidationError) as ctx:
            habit.clean()
        self.assertIn("connected_habit", ctx.exception.message_dict)

    def test_connected_habit_must_belong_to_same_user(self):
        habit = self.make_habit(connected_habit=self.other_pleasant)
        with self.assertRaises(ValidationError) as ctx:
            habit.clean()
        self.assertEqual(
            ctx.exception.message_dict["connected_habit"],
            ["Связанная привычка должна принадлежать тому же пользователю."],
        )

    def test_save_runs_full_clean(self):
        with self.assertRaises(ValidationError):
            self.make_habit(time_to_complete=200).save()

    def test_save_skip_clean_bypasses_validation(self):
        habit = self.make_habit(connected_habit=self.non_pleasant)
        with patch.object(habit, "full_clean") as mock_clean:
            habit.save(skip_clean=True)
        mock_clean.assert_not_called()
        habit.refresh_from_db()
        self.assertEqual(habit.connected_habit, self.non_pleasant)

    def test_meta_options(self):
        self.assertEqual(Habit._meta.verbose_name, "Привычка")
        self.assertEqual(Habit._meta.verbose_name_plural, "Привычки")
        self.assertEqual(Habit._meta.ordering, ["-created_at"])
        self.assertEqual(len(Habit._meta.constraints), 5)


class HabitReminderTests(TestCase):
    def setUp(self):
        self.user = create_user()

    @patch("habits.models.timezone.localtime", side_effect=fake_localtime)
    def test_compute_next_reminder_today_when_time_not_passed(self, _mock):
        habit = Habit(user=self.user, **habit_data(time=time(14, 0)))
        self.assertEqual(
            habit.compute_next_reminder(),
            dj_timezone.make_aware(datetime(2026, 6, 15, 14, 0)),
        )

    @patch("habits.models.timezone.localtime", side_effect=fake_localtime)
    def test_compute_next_reminder_tomorrow_when_time_passed(self, _mock):
        habit = Habit(user=self.user, **habit_data(time=time(12, 0)))
        self.assertEqual(
            habit.compute_next_reminder(),
            dj_timezone.make_aware(datetime(2026, 6, 16, 12, 0)),
        )

    @patch("habits.models.timezone.localtime", side_effect=fake_localtime)
    def test_compute_next_reminder_after_completion(self, _mock):
        tz = dj_timezone.get_current_timezone()
        last_completed = dj_timezone.make_aware(datetime(2026, 6, 10, 9, 0), tz)
        habit = Habit(
            user=self.user,
            **habit_data(time=time(14, 0), period=3, last_completed_at=last_completed),
        )
        self.assertEqual(
            habit.compute_next_reminder(),
            dj_timezone.make_aware(datetime(2026, 6, 13, 14, 0)),
        )

    def test_create_sets_next_reminder_automatically(self):
        habit = create_habit(self.user)
        self.assertIsNotNone(habit.next_reminder)

    def test_create_keeps_explicit_next_reminder(self):
        explicit = dj_timezone.now() + timedelta(days=2)
        habit = create_habit(self.user, next_reminder=explicit)
        self.assertEqual(habit.next_reminder, explicit)

    @patch("habits.models.timezone.localtime", side_effect=fake_localtime)
    def test_mark_completed_with_explicit_time(self, _mock):
        habit = create_habit(self.user, period=2, time=time(14, 0))
        when = dj_timezone.make_aware(datetime(2026, 6, 15, 13, 0))
        habit.mark_completed(when=when)
        habit.refresh_from_db()
        self.assertEqual(habit.last_completed_at, when)
        self.assertEqual(
            habit.next_reminder, dj_timezone.make_aware(datetime(2026, 6, 17, 14, 0))
        )

    def test_mark_completed_default_time(self):
        habit = create_habit(self.user)
        before = dj_timezone.now()
        habit.mark_completed()
        after = dj_timezone.now()
        habit.refresh_from_db()
        self.assertIsNotNone(habit.last_completed_at)
        self.assertLessEqual(before, habit.last_completed_at)
        self.assertLessEqual(habit.last_completed_at, after)
        self.assertIsNotNone(habit.next_reminder)
