
# Register your models here.
from django.contrib import admin

from .models import Habit


@admin.register(Habit)
class HabitAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "action",
        "time",
        "period",
        "a_pleasant_habit",
        "public",
        "next_reminder",
        "last_completed_at",
    )
    list_filter = ("a_pleasant_habit", "public", "period")
    search_fields = ("action", "place", "user__username", "user__email")
    readonly_fields = (
        "next_reminder",
        "last_completed_at",
        "created_at",
        "updated_at",
    )
    raw_id_fields = ("user", "connected_habit")