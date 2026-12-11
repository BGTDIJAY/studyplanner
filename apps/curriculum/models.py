"""Curriculum models: Subject and Topic."""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Subject(models.Model):
    """A study subject owned by a student."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="subjects",
    )
    name = models.CharField(max_length=150)
    exam_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "name"],
                name="uniq_subject_name_per_user",
            ),
        ]

    def __str__(self) -> str:
        """Return subject name."""
        return self.name


class Topic(models.Model):
    """A syllabus topic within a Subject, optionally grouped into chapters."""

    subject = models.ForeignKey(
        Subject,
        on_delete=models.CASCADE,
        related_name="topics",
    )
    name = models.CharField(max_length=200)
    chapter = models.CharField(max_length=150, blank=True, default="")
    weightage = models.PositiveSmallIntegerField(
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(10)],
    )
    order = models.PositiveIntegerField(default=0)
    prerequisites = models.ManyToManyField(
        "self",
        symmetrical=False,
        blank=True,
        related_name="dependent_topics",
    )

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["subject", "name"],
                name="uniq_topic_name_per_subject",
            ),
        ]

    def __str__(self) -> str:
        """Return topic name."""
        return self.name
