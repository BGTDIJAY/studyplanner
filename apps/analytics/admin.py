"""Admin configuration for analytics models."""

from django.contrib import admin

from apps.analytics.models import MasteryHistory, TopicMastery


@admin.register(TopicMastery)
class TopicMasteryAdmin(admin.ModelAdmin):
    """Admin view for TopicMastery."""

    list_display = (
        "user",
        "topic",
        "mastery",
        "attempts",
        "correct_count",
        "confidence",
        "label",
        "last_activity_at",
    )
    list_filter = ("label",)
    search_fields = ("user__email", "topic__name")


@admin.register(MasteryHistory)
class MasteryHistoryAdmin(admin.ModelAdmin):
    """Admin view for MasteryHistory."""

    list_display = ("user", "topic", "mastery", "label", "recorded_at")
    list_filter = ("label",)
    search_fields = ("user__email", "topic__name")
