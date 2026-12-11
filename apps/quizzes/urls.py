"""Web URL routes for quizzes."""

from django.urls import path

from apps.quizzes.views import quiz_list_view, quiz_results_view, quiz_start_view, quiz_take_view

app_name = "quizzes"

urlpatterns = [
    path("", quiz_list_view, name="quiz_list"),
    path("start/", quiz_start_view, name="quiz_start"),
    path("<int:quiz_id>/take/", quiz_take_view, name="quiz_take"),
    path("<int:quiz_id>/results/", quiz_results_view, name="quiz_results"),
]
