"""Dashboard app configuration."""

from django.apps import AppConfig


class DashboardConfig(AppConfig):
    """AppConfig for dashboard."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.dashboard"
