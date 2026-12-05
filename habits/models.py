from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Habit(models.Model):
    """Модель привычки"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="habits"
    )
    name_habit = models.CharField(max_length=100, verbose_name="Название привычки")
    place = models.CharField(max_length=200, verbose_name="Место выполнения привычки")
    time = models.TimeField(verbose_name="Время выполнения привычки")
    action = models.CharField(max_length=100, verbose_name="Действие")
    a_pleasant_habit = models.BooleanField(
        default=False, verbose_name="Это приятная привычка"
    )
    connected_habit = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        verbose_name="Связанная привычка",
        related_name="linked_to",
        limit_choices_to={"a_pleasant_habit": True},
    )
    period = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(7)],
        verbose_name="Периодичность выполнения привычки",
    )
    remuneration = models.CharField(
        max_length=100, null=True, blank=True, verbose_name="Вознаграждение"
    )
    time_to_complete = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(120)],
        verbose_name="Время на выполнение привычки",
    )
    public = models.BooleanField(default=False, verbose_name="Признак публичности")

    next_reminder = models.DateTimeField(
        null=True, blank=True, verbose_name="Следующее напоминание"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Привычка"
        verbose_name_plural = "Привычки"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} @ {self.time} — {self.place}"

    def clean(self):
        errors = {}

        if self.remuneration and self.connected_habit:
            errors["remuneration"] = (
                "Нельзя одновременно указать вознаграждение и связанную привычку."
            )

        if self.time_to_complete is not None and not 1 <= self.time_to_complete <= 120:
            errors["time_to_complete"] = (
                "Время выполнения должно быть от 1 до 120 секунд."
            )

        if self.connected_habit and not self.connected_habit.a_pleasant_habit:
            errors["connected_habit"] = "Связанная привычка должна быть приятной."

        if self.a_pleasant_habit and (self.remuneration or self.connected_habit):
            errors["a_pleasant_habit"] = (
                "У приятной привычки не может быть вознаграждения или связанной привычки."
            )

        if self.period is not None and not 1 <= self.period <= 7:
            errors["period"] = "Периодичность должна быть от 1 до 7 дней."

        if self.pk and self.connected_habit_id == self.pk:
            errors["connected_habit"] = "Привычка не может ссылаться сама на себя."

        if (
            self.connected_habit
            and self.user_id
            and self.connected_habit.user_id != self.user_id
        ):
            errors["connected_habit"] = (
                "Связанная привычка должна принадлежать тому же пользователю."
            )

        if errors:
            raise ValidationError(errors)

    def compute_next_reminder(self):
        """Ближайшее наступление habit.time (сегодня/завтра)."""
        now = timezone.localtime()
        candidate = now.replace(
            hour=self.time.hour, minute=self.time.minute,
            second=0, microsecond=0,
        )
        if candidate <= now:
            candidate += timedelta(days=1)
        return candidate