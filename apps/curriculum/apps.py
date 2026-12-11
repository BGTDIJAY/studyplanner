"""Curriculum app configuration."""

from django.apps import AppConfig


class CurriculumConfig(AppConfig):
    """AppConfig for curriculum."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.curriculum"
