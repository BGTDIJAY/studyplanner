"""Admin configuration for curriculum models."""

from django.contrib import admin

from apps.curriculum.models import Subject, Topic


class TopicInline(admin.TabularInline):
    """Inline topic editor inside Subject admin."""

    model = Topic
    extra = 0
    fields = ("order", "name", "chapter", "weightage")


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    """Admin configuration for Subject."""

    list_display = ("name", "user", "exam_date", "created_at")
    list_filter = ("exam_date",)
    search_fields = ("name", "user__email")
    inlines = [TopicInline]


@admin.register(Topic)
class TopicAdmin(admin.ModelAdmin):
    """Admin configuration for Topic."""

    list_display = ("name", "subject", "chapter", "weightage", "order")
    list_filter = ("weightage",)
    search_fields = ("name", "chapter", "subject__name")
