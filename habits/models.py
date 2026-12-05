from django.conf import settings
from django.db import models


class Habit(models.Model):
    """Модель привычки"""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="habits"
    )
    place = models.CharField(max_length=200, verbose_name="Место выполнения привычки")
    time = models.TimeField(verbose_name="Время выполнения привычки")
    action = models.CharField(max_length=100, verbose_name="Действие")
    a_pleasant_habit = models.BooleanField(
        default=False, verbose_name="Это приятная привычка"
    )
    connected_habit = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="Связанная привычка",
        related_name="linked_to",
        limit_choices_to={"a_pleasant_habit": True},
    )
    period = models.IntegerField(
        default=1, verbose_name="Периодичность выполнения привычки"
    )
    remuneration = models.CharField(
        max_length=100, null=True, blank=True, verbose_name="Вознаграждение"
    )
    time_to_complete = models.IntegerField(verbose_name="Время на выполнение привычки")
    public = models.BooleanField(default=False, verbose_name="Признак публичности")


    def clean(self):
        """Вызывается при full_clean(): админка, формы, shell."""
        super().clean()

        # validate_time_to_complete(self.time_to_complete)
