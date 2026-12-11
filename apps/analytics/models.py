"""Analytics models: TopicMastery and MasteryHistory."""

from django.conf import settings
from django.db import models

from apps.curriculum.models import Topic


class TopicMastery(models.Model):
    """Tracks deterministic per-student, per-topic mastery and classification."""

    class Label(models.TextChoices):
        NOT_ASSESSED = "not_assessed", "Not assessed"
        NEEDS_MORE_DATA = "needs_more_data", "Needs more data"
        WEAK = "weak", "Weak"
        DEVELOPING = "developing", "Developing"
        STRONG = "strong", "Strong"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="topic_masteries",
    )
    topic = models.ForeignKey(
        Topic,
        on_delete=models.CASCADE,
        related_name="masteries",
    )
    mastery = models.FloatField(null=True, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    correct_count = models.PositiveIntegerField(default=0)
    confidence = models.FloatField(default=0.0)
    label = models.CharField(
        max_length=24,
        choices=Label.choices,
        default=Label.NOT_ASSESSED,
    )
    last_activity_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "topic"], name="idx_topicmastery_user_topic"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "topic"],
                name="uniq_topicmastery_user_topic",
            ),
        ]

    def __str__(self) -> str:
        """Return summary string."""
        score = f"{self.mastery:.2f}" if self.mastery is not None else "N/A"
        return f"{self.user_id}:{self.topic.name} ({self.get_label_display()} {score})"


class MasteryHistory(models.Model):
    """Historical mastery and classification snapshots for trend charts."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mastery_history",
    )
    topic = models.ForeignKey(
        Topic,
        on_delete=models.CASCADE,
        related_name="mastery_history",
    )
    mastery = models.FloatField()
    label = models.CharField(
        max_length=24,
        choices=TopicMastery.Label.choices,
    )
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["recorded_at", "id"]

    def __str__(self) -> str:
        """Return historical snapshot string."""
        return f"{self.topic.name}: {self.mastery:.2f} ({self.label})"
