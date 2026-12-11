"""Quiz engine models: Question, Quiz, QuizQuestion, and QuizAnswer."""

import hashlib
import re

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.curriculum.models import Subject, Topic

WHITESPACE_RE = re.compile(r"\s+")


def compute_question_text_hash(text: str) -> str:
    """Return a normalized SHA-256 hash of question text for deduplication."""
    normalized = WHITESPACE_RE.sub(" ", text.strip().lower())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


class Question(models.Model):
    """Multiple-choice practice/quiz question tied to a Topic."""

    class Difficulty(models.TextChoices):
        EASY = "easy", "Easy"
        MEDIUM = "medium", "Medium"
        HARD = "hard", "Hard"

    class Source(models.TextChoices):
        SEED = "seed", "Seed"
        LLM = "llm", "LLM"
        MANUAL = "manual", "Manual"

    topic = models.ForeignKey(
        Topic,
        on_delete=models.CASCADE,
        related_name="questions",
    )
    text = models.TextField()
    options = models.JSONField()
    correct_index = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(3)],
    )
    difficulty = models.CharField(
        max_length=16,
        choices=Difficulty.choices,
        default=Difficulty.MEDIUM,
    )
    concept_tag = models.CharField(max_length=120, default="general")
    explanation = models.TextField(blank=True, default="")
    source = models.CharField(
        max_length=16,
        choices=Source.choices,
        default=Source.SEED,
    )
    model_name = models.CharField(max_length=100, blank=True, default="")
    prompt_version = models.CharField(max_length=32, blank=True, default="")
    text_hash = models.CharField(max_length=64, editable=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]
        indexes = [
            models.Index(
                fields=["topic", "difficulty", "is_active"],
                name="idx_question_topic_diff_active",
            ),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["topic", "text_hash"],
                name="uniq_question_text_hash_per_topic",
            ),
        ]

    def save(self, *args: object, **kwargs: object) -> None:
        """Compute normalized text_hash before saving."""
        self.text_hash = compute_question_text_hash(self.text)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        """Return truncated question text."""
        return self.text[:60]


class Quiz(models.Model):
    """A quiz attempt by a student on a Subject."""

    class QuizType(models.TextChoices):
        DIAGNOSTIC = "diagnostic", "Diagnostic"
        TARGETED = "targeted", "Targeted"
        CUSTOM = "custom", "Custom"

    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In Progress"
        COMPLETED = "completed", "Completed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="quizzes",
    )
    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="quizzes",
    )
    type = models.CharField(
        max_length=16,
        choices=QuizType.choices,
        default=QuizType.DIAGNOSTIC,
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
    )
    questions = models.ManyToManyField(
        Question,
        through="QuizQuestion",
        related_name="quizzes",
    )
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    score = models.FloatField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at", "-id"]

    def __str__(self) -> str:
        """Return quiz summary."""
        return f"{self.get_type_display()} Quiz ({self.subject.name})"


class QuizQuestion(models.Model):
    """Ordered link between a Quiz and its selected Questions."""

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name="quiz_questions",
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="quiz_links",
    )
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["quiz", "question"],
                name="uniq_question_per_quiz",
            ),
        ]


class QuizAnswer(models.Model):
    """Student's recorded answer to a single Question in a Quiz."""

    quiz = models.ForeignKey(
        Quiz,
        on_delete=models.CASCADE,
        related_name="answers",
    )
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="quiz_answers",
    )
    selected_index = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(3)],
    )
    is_correct = models.BooleanField()
    time_taken_sec = models.PositiveIntegerField(default=0)
    answered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["answered_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["quiz", "question"],
                name="uniq_answer_per_quiz_question",
            ),
        ]

    def __str__(self) -> str:
        """Return answer correctness summary."""
        return f"Quiz {self.quiz_id} Q{self.question_id}: {'OK' if self.is_correct else 'Wrong'}"
