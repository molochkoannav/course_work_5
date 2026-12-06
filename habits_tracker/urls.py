
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("habits/", include("habits.urls"), name="habits"),
    path("users/", include("users.urls"), name="users"),
     path("telegram/", include("telegram_bot.urls")),

]
