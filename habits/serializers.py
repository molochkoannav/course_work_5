from rest_framework import serializers
from .models import Habit


class HabitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Habit
        fields = (
            "id", "user", "place", "time", "action",
            "is_pleasant", "related_habit", "periodicity",
            "reward", "duration", "is_public",
            "created_at", "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


