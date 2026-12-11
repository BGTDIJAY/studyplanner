"""DRF serializers for Quiz endpoints (never leaks answers during active quiz)."""

from rest_framework import serializers

from apps.quizzes.models import Question, Quiz, QuizAnswer


class QuizQuestionPublicSerializer(serializers.ModelSerializer):
    """Question payload for an in-progress quiz (no correct_index or explanation)."""

    topic_name = serializers.CharField(source="topic.name", read_only=True)

    class Meta:
        model = Question
        fields = ("id", "topic", "topic_name", "text", "options", "difficulty", "concept_tag")


class QuizQuestionReviewSerializer(serializers.ModelSerializer):
    """Question payload after completion (includes answer key and explanation)."""

    topic_name = serializers.CharField(source="topic.name", read_only=True)

    class Meta:
        model = Question
        fields = (
            "id",
            "topic",
            "topic_name",
            "text",
            "options",
            "correct_index",
            "difficulty",
            "concept_tag",
            "explanation",
        )


class QuizCreateSerializer(serializers.Serializer):
    """Input serializer for POST /api/quizzes/."""

    subject_id = serializers.IntegerField(min_value=1)
    type = serializers.ChoiceField(
        choices=Quiz.QuizType.choices,
        default=Quiz.QuizType.DIAGNOSTIC,
    )
    topic_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )
    length = serializers.IntegerField(min_value=1, max_value=50, default=10)


class QuizAnswerCreateSerializer(serializers.Serializer):
    """Input serializer for POST /api/quizzes/{id}/answers/."""

    question_id = serializers.IntegerField(min_value=1)
    selected_index = serializers.IntegerField(min_value=0, max_value=3)
    time_taken_sec = serializers.IntegerField(min_value=0, required=False, default=0)


class QuizAnswerSerializer(serializers.ModelSerializer):
    """Serializer for recorded QuizAnswer."""

    class Meta:
        model = QuizAnswer
        fields = ("id", "question", "selected_index", "time_taken_sec", "answered_at")
