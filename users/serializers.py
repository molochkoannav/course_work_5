from rest_framework import serializers

from .models import CustomUser


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ["id", "email"]
        read_only_fields = ["id", "email"]


class RegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomUser
        fields = ["id", "email", "password"]
        extra_kwargs = {"password": {"write_only": True}}
        # read_only_fields = ["id","email"]

    def create(self, validated_data):
        user = CustomUser.objects.create_user(
            validated_data["email"], validated_data["password"]
        )
        return user
