"""DRF API URL routes for quizzes."""

from django.urls import path

from apps.quizzes.api_views import (
    QuizAnswerAPIView,
    QuizCompleteAPIView,
    QuizCreateAPIView,
    QuizDetailAPIView,
)

app_name = "quizzes_api"

urlpatterns = [
    path("quizzes/", QuizCreateAPIView.as_view(), name="quiz_create"),
    path("quizzes/<int:quiz_id>/", QuizDetailAPIView.as_view(), name="quiz_detail"),
    path("quizzes/<int:quiz_id>/answers/", QuizAnswerAPIView.as_view(), name="quiz_answer"),
    path("quizzes/<int:quiz_id>/complete/", QuizCompleteAPIView.as_view(), name="quiz_complete"),
]
