"""Tests for M0 setup, custom User, web auth, and DRF auth endpoints."""

import pytest
from django.conf import settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.services import normalize_email, register_user, update_user_profile
from config.celery import app as celery_app
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def test_settings_and_celery_loaded() -> None:
    """Verify tunable config and Celery app initialization."""
    cfg = settings.STUDYPLANNER_CONFIG
    assert cfg["ALPHA"]["hard"] == 0.30
    assert cfg["WEAK_THRESHOLD"] == 0.50
    assert cfg["STRONG_THRESHOLD"] == 0.75
    assert cfg["SPACED_REPETITION_DAYS"] == [1, 3, 7, 14]
    assert celery_app.main == "studyplanner"


def test_register_user_service_normalizes_email_and_timezone() -> None:
    """Service layer normalizes emails and falls back invalid timezones to UTC."""
    user = register_user(
        email="  Aarav.Sharma@Example.COM ",
        password="ValidPassword99!",
        name="Aarav Sharma",
        level=User.EducationLevel.JEE,
        timezone="Invalid/Zone",
    )
    assert user.email == "aarav.sharma@example.com"
    assert user.timezone == "UTC"
    assert user.check_password("ValidPassword99!")
    assert normalize_email(" Foo@Bar.com ") == "foo@bar.com"


def test_superuser_creation() -> None:
    """Custom manager creates superusers using email."""
    admin_user = User.objects.create_superuser(
        email="admin@example.com",
        password="AdminPassword99!",
    )
    assert admin_user.is_staff is True
    assert admin_user.is_superuser is True


def test_unauthenticated_redirects_from_protected_views(client) -> None:
    """Anonymous users are redirected to login for dashboard and profile."""
    home_resp = client.get(reverse("dashboard:home"))
    assert home_resp.status_code == 302
    assert reverse("accounts:login") in home_resp.url

    profile_resp = client.get(reverse("accounts:profile"))
    assert profile_resp.status_code == 302
    assert reverse("accounts:login") in profile_resp.url


def test_web_register_login_profile_logout_flow(client) -> None:
    """Student can register, view dashboard, update profile, log out, and log back in."""
    reg_resp = client.post(
        reverse("accounts:register"),
        data={
            "email": "aarav@example.com",
            "name": "Aarav",
            "level": User.EducationLevel.JEE,
            "timezone": "Asia/Kolkata",
            "password": "StrongPassword123!",
            "password_confirm": "StrongPassword123!",
        },
    )
    assert reg_resp.status_code == 302
    assert reg_resp.url == reverse("dashboard:home")

    home_resp = client.get(reverse("dashboard:home"))
    assert home_resp.status_code == 200
    assert b"Aarav" in home_resp.content

    profile_resp = client.post(
        reverse("accounts:profile"),
        data={
            "name": "Aarav S.",
            "level": User.EducationLevel.UNIVERSITY,
            "timezone": "UTC",
        },
    )
    assert profile_resp.status_code == 302
    user = User.objects.get(email="aarav@example.com")
    assert user.name == "Aarav S."
    assert user.level == User.EducationLevel.UNIVERSITY
    assert user.timezone == "UTC"

    # Logout must be POST
    assert client.get(reverse("accounts:logout")).status_code == 405
    logout_resp = client.post(reverse("accounts:logout"))
    assert logout_resp.status_code == 302
    assert client.get(reverse("dashboard:home")).status_code == 302

    # Log back in
    login_resp = client.post(
        reverse("accounts:login"),
        data={"email": "aarav@example.com", "password": "StrongPassword123!"},
    )
    assert login_resp.status_code == 302
    assert client.get(reverse("dashboard:home")).status_code == 200


def test_api_auth_endpoints_and_isolation() -> None:
    """API register/login/me/logout enforce auth and isolate each user's own data."""
    api = APIClient()

    # Unauthenticated access rejected
    assert api.get("/api/auth/me/").status_code == 403
    assert api.post("/api/auth/logout/").status_code == 403

    # Register student 1
    reg = api.post(
        "/api/auth/register/",
        data={
            "email": "student1@example.com",
            "password": "StrongPassword123!",
            "name": "Student One",
            "level": User.EducationLevel.CLASS_11_12,
            "timezone": "Asia/Kolkata",
        },
        format="json",
    )
    assert reg.status_code == 201
    assert reg.data["email"] == "student1@example.com"

    # /me/ returns only authenticated user's profile
    me = api.get("/api/auth/me/")
    assert me.status_code == 200
    assert me.data["email"] == "student1@example.com"

    # Patch own profile
    patch = api.patch(
        "/api/auth/me/",
        data={"name": "Updated Student One", "timezone": "UTC"},
        format="json",
    )
    assert patch.status_code == 200
    assert patch.data["name"] == "Updated Student One"

    # Logout
    assert api.post("/api/auth/logout/").status_code == 200
    assert api.get("/api/auth/me/").status_code == 403

    # Create student 2 and verify login switches isolated identity
    user2 = UserFactory(email="student2@example.com", name="Student Two")
    update_user_profile(user2, name="Student Two", level=User.EducationLevel.NEET, timezone="UTC")

    bad_login = api.post(
        "/api/auth/login/",
        data={"email": "student2@example.com", "password": "wrong"},
        format="json",
    )
    assert bad_login.status_code == 401

    good_login = api.post(
        "/api/auth/login/",
        data={"email": "student2@example.com", "password": "StrongPass123!"},
        format="json",
    )
    assert good_login.status_code == 200
    me2 = api.get("/api/auth/me/")
    assert me2.status_code == 200
    assert me2.data["email"] == "student2@example.com"
    assert me2.data["name"] == "Student Two"
