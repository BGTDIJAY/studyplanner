"""Custom User model for studyplanner."""

from typing import Any

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models


class UserManager(BaseUserManager["User"]):
    """Custom manager for email-authenticated User model."""

    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra_fields: Any) -> "User":
        """Create and save a User with the given email and password."""
        if not email:
            raise ValueError("The Email field must be set.")
        normalized_email = self.normalize_email(email).lower()
        user = self.model(email=normalized_email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra_fields: Any) -> "User":
        """Create and save a regular student user."""
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(
        self, email: str, password: str | None = None, **extra_fields: Any
    ) -> "User":
        """Create and save a superuser."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Student user authenticated by email."""

    class EducationLevel(models.TextChoices):
        CLASS_9_10 = "class_9_10", "Class 9-10"
        CLASS_11_12 = "class_11_12", "Class 11-12"
        JEE = "jee", "JEE"
        NEET = "neet", "NEET"
        UNIVERSITY = "university", "University"
        SELF_LEARNER = "self_learner", "Self-learner"

    username = None  # type: ignore[assignment]
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=150, blank=True)
    level = models.CharField(
        max_length=32,
        choices=EducationLevel.choices,
        default=EducationLevel.CLASS_11_12,
    )
    timezone = models.CharField(max_length=64, default="UTC")

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()  # type: ignore[misc, assignment]

    def __str__(self) -> str:
        """Return display name or email."""
        return self.name or self.email
