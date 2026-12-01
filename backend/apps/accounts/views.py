from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView
from apps.audit.services import record_event
from .serializers import RegistrationSerializer, UserSerializer

class EmailTokenSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["email"] = user.email
        token["is_platform_super_admin"] = user.is_superuser
        return token

class LoginView(TokenObtainPairView):
    serializer_class = EmailTokenSerializer

class RegisterView(generics.CreateAPIView):
    serializer_class = RegistrationSerializer
    permission_classes = [permissions.AllowAny]
    def perform_create(self, serializer):
        user = serializer.save(is_active=False)
        record_event(actor=user, action="account.registration_pending", request=self.request, target=user)

class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)
