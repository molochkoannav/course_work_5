from rest_framework import permissions


class IsOwnerOrReadOnly(permissions.BasePermission):
    """
    - GET/HEAD/OPTIONS: публичные привычки — всем авторизованным,
      приватные — только владельцу.
    - Изменение/удаление: только владельцу.
    """

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return obj.public or obj.user == request.user
        return obj.user == request.user
