from datetime import time

from django.contrib.auth import get_user_model

from habits.models import Habit


def create_user(email="user@example.com", password="StrongPass123!", **kwargs):
    return get_user_model().objects.create_user(
        email=email, password=password, **kwargs
    )


def habit_data(**overrides):
    data = {
        "name_habit": "Утренняя зарядка",
        "place": "Дома",
        "time": time(9, 0),
        "action": "Сделать зарядку",
        "period": 1,
        "time_to_complete": 60,
    }
    data.update(overrides)
    return data


def create_habit(user, **overrides):
    return Habit.objects.create(user=user, **habit_data(**overrides))
