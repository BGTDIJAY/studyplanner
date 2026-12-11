"""LLM app configuration."""

from django.apps import AppConfig


class LlmConfig(AppConfig):
    """AppConfig for llm."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.llm"
