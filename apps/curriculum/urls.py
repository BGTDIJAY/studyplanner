"""Web URL routes for curriculum."""

from django.urls import path

from apps.curriculum.views import (
    subject_create_view,
    subject_delete_view,
    subject_detail_view,
    subject_edit_view,
    subject_list_view,
    topic_bulk_create_view,
    topic_create_view,
    topic_delete_view,
    topic_edit_view,
    topic_move_view,
)

app_name = "curriculum"

urlpatterns = [
    path("", subject_list_view, name="subject_list"),
    path("new/", subject_create_view, name="subject_create"),
    path("<int:subject_id>/", subject_detail_view, name="subject_detail"),
    path("<int:subject_id>/edit/", subject_edit_view, name="subject_edit"),
    path("<int:subject_id>/delete/", subject_delete_view, name="subject_delete"),
    path("<int:subject_id>/topics/add/", topic_create_view, name="topic_create"),
    path("<int:subject_id>/topics/bulk-add/", topic_bulk_create_view, name="topic_bulk_create"),
    path("<int:subject_id>/topics/<int:topic_id>/edit/", topic_edit_view, name="topic_edit"),
    path("<int:subject_id>/topics/<int:topic_id>/delete/", topic_delete_view, name="topic_delete"),
    path("<int:subject_id>/topics/<int:topic_id>/move/", topic_move_view, name="topic_move"),
]
