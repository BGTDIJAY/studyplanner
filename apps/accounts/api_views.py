"""DRF API views for authentication."""

from django.contrib.auth import login, logout
from rest_framework import permissions, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.serializers import LoginSerializer, RegisterSerializer, UserSerializer
from apps.accounts.services import authenticate_user, register_user, update_user_profile


class RegisterAPIView(APIView):
    """Register a new student and establish a session."""

    permission_classes = [permissions.AllowAny]

    def post(self, request: Request) -> Response:
        """Handle student registration."""
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = register_user(**serializer.validated_data)
        login(request._request, user)
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginAPIView(APIView):
    """Authenticate an existing student via session."""

    permission_classes = [permissions.AllowAny]

    def post(self, request: Request) -> Response:
        """Handle email/password login."""
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate_user(
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        if user is None:
            return Response(
                {"detail": "Invalid email or password."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        login(request._request, user)
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)


class LogoutAPIView(APIView):
    """End the current authenticated session."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request: Request) -> Response:
        """Log out the current session."""
        logout(request._request)
        return Response({"detail": "Signed out."}, status=status.HTTP_200_OK)


class MeAPIView(APIView):
    """Read or update the authenticated student's own profile."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request: Request) -> Response:
        """Return the current student's profile."""
        return Response(UserSerializer(request.user).data)

    def patch(self, request: Request) -> Response:
        """Update name, level, or timezone for the current student."""
        serializer = UserSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = update_user_profile(
            request.user,
            name=serializer.validated_data.get("name", request.user.name),
            level=serializer.validated_data.get("level", request.user.level),
            timezone=serializer.validated_data.get("timezone", request.user.timezone),
        )
        return Response(UserSerializer(user).data)
