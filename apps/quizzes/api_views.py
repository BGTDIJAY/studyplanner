"""DRF API views for quiz creation, taking, answer submission, and completion."""

from dataclasses import asdict

from rest_framework import permissions, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.curriculum.services import get_subject_for_user
from apps.quizzes.models import Quiz
from apps.quizzes.serializers import (
    QuizAnswerCreateSerializer,
    QuizAnswerSerializer,
    QuizCreateSerializer,
    QuizQuestionPublicSerializer,
    QuizQuestionReviewSerializer,
)
from apps.quizzes.services import (
    QuizValidationError,
    complete_quiz,
    create_quiz,
    get_quiz_for_user,
    get_quiz_summary,
    submit_answer,
)


def _serialize_quiz_detail(quiz: Quiz) -> dict:
    """Serialize quiz state; omit answer keys while status is in_progress."""
    ordered_questions = [
        link.question
        for link in quiz.quiz_questions.select_related("question", "question__topic").order_by(
            "order", "id"
        )
    ]
    is_completed = quiz.status == Quiz.Status.COMPLETED
    q_serializer_cls = (
        QuizQuestionReviewSerializer if is_completed else QuizQuestionPublicSerializer
    )

    payload = {
        "id": quiz.id,
        "subject": quiz.subject_id,
        "type": quiz.type,
        "status": quiz.status,
        "started_at": quiz.started_at,
        "completed_at": quiz.completed_at,
        "score": quiz.score,
        "questions": q_serializer_cls(ordered_questions, many=True).data,
    }
    if is_completed:
        summary = get_quiz_summary(quiz)
        payload["summary"] = asdict(summary)
    return payload


class QuizCreateAPIView(APIView):
    """POST /api/quizzes/ — Create a new quiz for the authenticated student."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request: Request) -> Response:
        """Create a diagnostic, targeted, or custom quiz."""
        serializer = QuizCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        subject = get_subject_for_user(request.user, serializer.validated_data["subject_id"])
        try:
            quiz = create_quiz(
                request.user,
                subject=subject,
                quiz_type=serializer.validated_data["type"],
                topic_ids=serializer.validated_data["topic_ids"],
                length=serializer.validated_data["length"],
            )
        except QuizValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(_serialize_quiz_detail(quiz), status=status.HTTP_201_CREATED)


class QuizDetailAPIView(APIView):
    """GET /api/quizzes/{id}/ — Fetch quiz questions without revealing answers."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request: Request, quiz_id: int) -> Response:
        """Return quiz details and ordered questions."""
        quiz = get_quiz_for_user(request.user, quiz_id)
        return Response(_serialize_quiz_detail(quiz))


class QuizAnswerAPIView(APIView):
    """POST /api/quizzes/{id}/answers/ — Submit a single answer."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request: Request, quiz_id: int) -> Response:
        """Record an answer for one question in the quiz."""
        quiz = get_quiz_for_user(request.user, quiz_id)
        serializer = QuizAnswerCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            answer = submit_answer(
                quiz,
                question_id=serializer.validated_data["question_id"],
                selected_index=serializer.validated_data["selected_index"],
                time_taken_sec=serializer.validated_data["time_taken_sec"],
            )
        except QuizValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(QuizAnswerSerializer(answer).data, status=status.HTTP_201_CREATED)


class QuizCompleteAPIView(APIView):
    """POST /api/quizzes/{id}/complete/ — Finalize quiz and return score & breakdown."""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request: Request, quiz_id: int) -> Response:
        """Complete the quiz and return score, per-topic breakdown, and explanations."""
        quiz = get_quiz_for_user(request.user, quiz_id)
        complete_quiz(quiz)
        quiz.refresh_from_db()
        return Response(_serialize_quiz_detail(quiz), status=status.HTTP_200_OK)
