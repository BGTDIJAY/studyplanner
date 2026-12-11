"""DRF serializers for authentication and user profile."""

from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.services import is_valid_timezone, normalize_email


class UserSerializer(serializers.ModelSerializer):
    """Public representation of the authenticated student user."""

    class Meta:
        model = User
        fields = ("id", "email", "name", "level", "timezone")
        read_only_fields = ("id", "email")

    def validate_timezone(self, value: str) -> str:
        """Validate IANA timezone string."""
        if not is_valid_timezone(value):
            raise serializers.ValidationError("Invalid IANA timezone.")
        return value


class RegisterSerializer(serializers.Serializer):
    """Payload validation for /api/auth/register/."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    name = serializers.CharField(max_length=150, required=False, default="")
    level = serializers.ChoiceField(
        choices=User.EducationLevel.choices,
        default=User.EducationLevel.CLASS_11_12,
    )
    timezone = serializers.CharField(max_length=64, default="UTC")

    def validate_email(self, value: str) -> str:
        """Ensure normalized email is unique."""
        email = normalize_email(value)
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def validate_password(self, value: str) -> str:
        """Apply Django's configured password validators."""
        validate_password(value)
        return value

    def validate_timezone(self, value: str) -> str:
        """Validate IANA timezone string."""
        if not is_valid_timezone(value):
            raise serializers.ValidationError("Invalid IANA timezone.")
        return value


class LoginSerializer(serializers.Serializer):
    """Payload validation for /api/auth/login/."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
