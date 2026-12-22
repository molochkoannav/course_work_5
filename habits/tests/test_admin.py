from django.contrib import admin
from django.test import TestCase

from habits.admin import HabitAdmin
from habits.models import Habit


class HabitAdminTests(TestCase):
    def test_habit_registered(self):
        self.assertIsInstance(admin.site._registry[Habit], HabitAdmin)
        self.assertIn("action", HabitAdmin.list_display)
        self.assertIn("public", HabitAdmin.list_filter)
        self.assertIn("user__email", HabitAdmin.search_fields)
        self.assertIn("next_reminder", HabitAdmin.readonly_fields)
        self.assertIn("connected_habit", HabitAdmin.raw_id_fields)
