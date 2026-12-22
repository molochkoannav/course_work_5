from django.conf import settings
from django.db import models


class TelegramUser(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="telegram_profile",
    )
    chat_id = models.BigIntegerField(unique=True, verbose_name="ID чата в Telegram")
    username = models.CharField(
        max_length=255, blank=True, null=True, verbose_name="Username в TG"
    )

    def __str__(self):
        return f"{self.user} — {self.chat_id}"

    class Meta:
        verbose_name = "Telegram пользователь"
        verbose_name_plural = "Telegram пользователи"
