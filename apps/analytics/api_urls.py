"""DRF API URL routes for analytics."""

from django.urls import path

from apps.analytics.api_views import SubjectMasteryAPIView, SubjectWeakTopicsAPIView

app_name = "analytics_api"

urlpatterns = [
    path(
        "subjects/<int:subject_id>/mastery/",
        SubjectMasteryAPIView.as_view(),
        name="subject_mastery",
    ),
    path(
        "subjects/<int:subject_id>/weak-topics/",
        SubjectWeakTopicsAPIView.as_view(),
        name="subject_weak_topics",
    ),
]
