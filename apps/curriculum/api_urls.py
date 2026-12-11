"""DRF API URL routes for curriculum."""

from django.urls import path

from apps.curriculum.api_views import (
    SubjectDetailAPIView,
    SubjectListCreateAPIView,
    TopicDetailAPIView,
    TopicListCreateAPIView,
)

app_name = "curriculum_api"

urlpatterns = [
    path("subjects/", SubjectListCreateAPIView.as_view(), name="subject_list"),
    path("subjects/<int:subject_id>/", SubjectDetailAPIView.as_view(), name="subject_detail"),
    path("subjects/<int:subject_id>/topics/", TopicListCreateAPIView.as_view(), name="topic_list"),
    path(
        "subjects/<int:subject_id>/topics/<int:topic_id>/",
        TopicDetailAPIView.as_view(),
        name="topic_detail",
    ),
]
