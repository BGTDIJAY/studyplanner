"""Service layer for account registration and profile updates."""

from zoneinfo import available_timezones

from django.contrib.auth import authenticate
from django.db import transaction

from apps.accounts.models import User

COMMON_TIMEZONES: tuple[str, ...] = (
    "UTC",
    "Asia/Kolkata",
    "America/New_York",
    "America/Chicago",
    "America/Los_Angeles",
    "Europe/London",
    "Europe/Berlin",
    "Asia/Singapore",
    "Australia/Sydney",
)


def is_valid_timezone(tz_name: str) -> bool:
    """Return True if tz_name is a recognized IANA timezone."""
    return tz_name in available_timezones()


def normalize_email(email: str) -> str:
    """Trim whitespace and lowercase an email address."""
    return email.strip().lower()


@transaction.atomic
def register_user(
    *,
    email: str,
    password: str,
    name: str = "",
    level: str = User.EducationLevel.CLASS_11_12,
    timezone: str = "UTC",
) -> User:
    """Create a new student user with normalized email and validated timezone."""
    clean_tz = timezone if is_valid_timezone(timezone) else "UTC"
    return User.objects.create_user(
        email=normalize_email(email),
        password=password,
        name=name.strip(),
        level=level,
        timezone=clean_tz,
    )


def authenticate_user(*, email: str, password: str) -> User | None:
    """Authenticate a user by normalized email and password."""
    return authenticate(username=normalize_email(email), password=password)


def update_user_profile(
    user: User,
    *,
    name: str,
    level: str,
    timezone: str,
) -> User:
    """Update mutable student profile fields."""
    user.name = name.strip()
    user.level = level
    if is_valid_timezone(timezone):
        user.timezone = timezone
    user.save(update_fields=["name", "level", "timezone"])
    return user
