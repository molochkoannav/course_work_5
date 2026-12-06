from rest_framework import serializers
from .models import Habit
from django.core.exceptions import ValidationError as DjangoValidationError

class ModelCleanMixin:
    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance = self.instance or self.Meta.model()
        if self.instance is None:
            instance = self.Meta.model.objects.get(pk=self.instance.pk)
        else:
            instance = self.Meta.model()
            request = self.context.get("request")
            if (
                request is not None
                and hasattr(request, "user")
                and "user" not in attrs
            ):
                instance.user = request.user


        for field, value in attrs.items():
            setattr(instance, field, value)
        try:
            instance.full_clean()
        except DjangoValidationError as exc:
            errors = getattr(exc, "message_dict", None) or {"non_field_errors": exc.messages}
            raise serializers.ValidationError(errors)
        return attrs
    
class HabitSerializer( ModelCleanMixin, serializers.ModelSerializer):
    user = serializers.HiddenField(default=serializers.CurrentUserDefault())

    class Meta:
        model = Habit
        fields = (
            "id",
            "user",
            "name_habit",
            "place",
            "time",
            "action",
            "a_pleasant_habit",
            "connected_habit",
            "period",
            "remuneration",
            "time_to_complete",
            "public",
            "next_reminder",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "next_reminder", "created_at", "updated_at")


    def _sync_next_reminder(self, habit, old_time=None, old_period=None):
        if (
            habit.next_reminder is None
            or (old_time is not None and old_time != habit.time)
            or (old_period is not None and old_period != habit.period)
        ):
            habit.next_reminder = habit.compute_next_reminder()

    def create(self, validated_data):
        habit = Habit(**validated_data)
        habit.full_clean()
        self._sync_next_reminder(habit)
        habit.save()
        return habit

    def update(self, instance, validated_data):
        old_time, old_period = instance.time, instance.period
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.full_clean()  
        self._sync_next_reminder(instance, old_time=old_time, old_period=old_period)
        instance.save()
        return instance
