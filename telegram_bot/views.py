
# Create your views here.
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from .models import TelegramUser
from .serializers import TelegramUserSerializer

class BindTelegramView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = TelegramUserSerializer(data=request.data)
        if serializer.is_valid():
            # update_or_create позволит перепривязать, если нужно
            tg_user, created = TelegramUser.objects.update_or_create(
                user=request.user,
                defaults={
                    "chat_id": serializer.validated_data["chat_id"], # type: ignore
                    "username": serializer.validated_data.get("username", "") # type: ignore
                }
            )
            return Response({"status": "ok", "chat_id": tg_user.chat_id}, status=200)
        return Response(serializer.errors, status=400)