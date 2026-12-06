from rest_framework.pagination import PageNumberPagination, LimitOffsetPagination


class HabitPagination(PageNumberPagination):
    page_size = 5