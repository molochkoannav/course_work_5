from django.conf import settings
from django.db import models


class TelegramUser(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    chat_id = models.IntegerField(unique=True)
    username = models.CharField(max_length=100, blank=True, null=True)
