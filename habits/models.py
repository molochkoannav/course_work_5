from datetime import datetime, time, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class Habit(models.Model):
    """Модель привычки."""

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
        null=True,
        blank=True,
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
    last_completed_at = models.DateTimeField(
        null=True, blank=True, verbose_name="Последнее выполнение"
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Привычка"
        verbose_name_plural = "Привычки"
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=models.Q(period__gte=1) & models.Q(period__lte=7),
                name="habit_period_between_1_and_7",
            ),
            models.CheckConstraint(
                condition=models.Q(time_to_complete__gte=1)
                & models.Q(time_to_complete__lte=120),
                name="habit_time_to_complete_between_1_and_120",
            ),
            # Нельзя одновременно вознаграждение и связанная привычка
            models.CheckConstraint(
                condition=~(
                    models.Q(connected_habit__isnull=False)
                    & ~models.Q(remuneration__isnull=True)
                    & ~models.Q(remuneration="")
                ),
                name="habit_no_reward_and_connected_habit",
            ),
            # У приятной привычки не может быть вознаграждения или связи
            models.CheckConstraint(
                condition=~(
                    models.Q(a_pleasant_habit=True)
                    & (
                        (
                            ~models.Q(remuneration__isnull=True)
                            & ~models.Q(remuneration="")
                        )
                        | models.Q(connected_habit__isnull=False)
                    )
                ),
                name="habit_pleasant_no_reward_no_link",
            ),
            # Нельзя ссылаться на себя
            models.CheckConstraint(
                condition=~models.Q(connected_habit_id=models.F("id")),
                name="habit_no_self_reference",
            ),
        ]
    def __str__(self) -> str:
        return f"{self.action} @ {self.time} — {self.place}"

    # ---------- валидация ----------

    def clean(self):
        errors: dict[str, str] = {}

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
                "У приятной привычки не может быть вознаграждения "
                "или связанной привычки."
            )

        if self.period is not None and not 1 <= self.period <= 7:
            errors["period"] = "Периодичность должна быть от 1 до 7 дней."

        if self.pk and self.connected_habit== self.pk:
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

    # ---------- сохранение ----------

    def save(self, *args, **kwargs):
        skip_clean = kwargs.pop("skip_clean", False)
        if not skip_clean:
            self.full_clean()

        if self._state.adding and self.next_reminder is None:
            self.next_reminder = self.compute_next_reminder()

        super().save(*args, **kwargs)

    # ---------- расписание ----------

    def compute_next_reminder(self) -> datetime:
        """
        Ближайшее напоминание с учётом периодичности.

        - Если привычка ещё ни разу не выполнялась — ближайшее наступление
          self.time (сегодня, если ещё не прошло, иначе завтра).
        - Если выполнялась — last_completed_at.date() + period дней в self.time.
          Если это уже в прошлом (просрочка) — оставляем в прошлом, чтобы
          бот увидел next_reminder <= now и отправил «вы пропустили».
        """
        now = timezone.localtime()
        tz = timezone.get_current_timezone()

        if self.last_completed_at is not None:
            base_date = timezone.localtime(self.last_completed_at).date() + timedelta(
                days=self.period
            )
            return timezone.make_aware(
                datetime.combine(base_date, self.time), tz
            )

        candidate = timezone.make_aware(
            datetime.combine(now.date(), self.time), tz
        )
        if candidate <= now:
            candidate += timedelta(days=1)
        return candidate

    def mark_completed(self, when: datetime | None = None) -> None:
        """Отметить выполнение и пересчитать next_reminder."""
        self.last_completed_at = when or timezone.now()
        self.next_reminder = self.compute_next_reminder()
        self.save(
            update_fields=[
                "last_completed_at",
                "next_reminder",
                "updated_at",
            ],
            skip_clean=True,
        )
    user_id = None