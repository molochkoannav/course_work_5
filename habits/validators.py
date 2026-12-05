from django.core.exceptions import ValidationError


def validate_reward_and_related_habit(remuneration, habit, a_pleasant_habit=False):
    """Нельзя одновременно указать вознаграждение и связанную привычку.
    Для приятной привычки оба поля должны быть пустыми."""
    pass