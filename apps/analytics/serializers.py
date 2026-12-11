"""DRF serializers for mastery and weak-topic endpoints."""

from rest_framework import serializers


class TopicMasteryReportSerializer(serializers.Serializer):
    """Serializer for TopicMasteryReport dataclass."""

    topic_id = serializers.IntegerField()
    topic_name = serializers.CharField()
    chapter = serializers.CharField()
    weightage = serializers.IntegerField()
    mastery = serializers.FloatField(allow_null=True)
    effective_mastery = serializers.FloatField()
    attempts = serializers.IntegerField()
    correct_count = serializers.IntegerField()
    confidence = serializers.FloatField()
    label = serializers.CharField()
    label_display = serializers.CharField()
    recurring_gaps = serializers.ListField(child=serializers.CharField())
    reason = serializers.CharField()
    last_activity_at = serializers.DateTimeField(allow_null=True)
