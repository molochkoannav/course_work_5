from rest_framework.pagination import LimitOffsetPagination


class HabitPagination(LimitOffsetPagination):
    """Пагинация привычек: по 5 записей на страницу (limit/offset)."""

    default_limit = 5
    max_limit = 5
