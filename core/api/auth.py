from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework import serializers, status
from rest_framework.authtoken.models import Token
from django.db import IntegrityError, transaction

from core.serializers import RoleLoginSerializer, SignupSerializer, UserSerializer


class SignupView(generics.CreateAPIView):
    serializer_class = SignupSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                self.perform_create(serializer)
        except (IntegrityError, ValueError):
            raise serializers.ValidationError(
                {"email": "An account with this email and account type already exists."}
            )
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)


class RoleLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RoleLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        token, _ = Token.objects.get_or_create(user=serializer.validated_data["user"])
        return Response({"token": token.key})


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)
