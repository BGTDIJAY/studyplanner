"""Planner app configuration."""

from django.apps import AppConfig


class PlannerConfig(AppConfig):
    """AppConfig for planner."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.planner"
