"""Web URL routes for analytics."""

from django.urls import path

from apps.analytics.views import subject_mastery_view

app_name = "analytics"

urlpatterns = [
    path("subjects/<int:subject_id>/mastery/", subject_mastery_view, name="subject_mastery"),
]
