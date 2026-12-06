
from django.db.models import Q
from rest_framework.generics import (
    CreateAPIView,
    DestroyAPIView,
    ListAPIView,
    RetrieveAPIView,
    UpdateAPIView,
    get_object_or_404,
)
from rest_framework.viewsets import ModelViewSet
from habits.models import Habit
from habits.pagination import HabitPagination
from habits.permissions import IsOwnerOrReadOnly
from habits.serializers import HabitSerializer
from rest_framework.permissions import IsAuthenticated

class HabitViewSet(ModelViewSet):
    queryset = Habit.objects.all()
    serializer_class = HabitSerializer
    permission_classes = [IsAuthenticated, IsOwnerOrReadOnly]
    pagination_class = HabitPagination
    def get_queryset(self):
        """
        Возвращаем список привычек:
        1. Свои привычки (публичные и приватные).
        2. Чужие, но ТОЛЬКО если они публичные.
        """
        user = self.request.user
        return Habit.objects.filter(
            Q(user=user) | Q(public=True)
        ).order_by('-created_at')

    def perform_create(self, serializer):
        """При создании автоматически привязываем автора."""
        serializer.save(user=self.request.user)