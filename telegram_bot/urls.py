from django.urls import path

from .views import BindTelegramView

urlpatterns = [
    path("", BindTelegramView.as_view(), name="bind-telegram"),
]
