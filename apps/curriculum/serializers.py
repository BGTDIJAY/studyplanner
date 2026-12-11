"""DRF serializers for curriculum Subject and Topic endpoints."""

from rest_framework import serializers

from apps.curriculum.models import Subject, Topic


class TopicSerializer(serializers.ModelSerializer):
    """Serializer for syllabus Topic objects."""

    prerequisites = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Topic.objects.all(),
        required=False,
    )

    class Meta:
        model = Topic
        fields = ("id", "subject", "name", "chapter", "weightage", "order", "prerequisites")
        read_only_fields = ("id", "subject")


class TopicInputSerializer(serializers.Serializer):
    """Input validation for creating or updating a Topic via API."""

    name = serializers.CharField(max_length=200)
    chapter = serializers.CharField(max_length=150, required=False, default="", allow_blank=True)
    weightage = serializers.IntegerField(min_value=1, max_value=10, required=False, default=5)
    order = serializers.IntegerField(min_value=1, required=False, allow_null=True)
    prerequisite_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        default=list,
    )


class SubjectSerializer(serializers.ModelSerializer):
    """Serializer for Subject with nested read-only topics."""

    topics = TopicSerializer(many=True, read_only=True)

    class Meta:
        model = Subject
        fields = ("id", "name", "exam_date", "created_at", "topics")
        read_only_fields = ("id", "created_at", "topics")


class SubjectInputSerializer(serializers.Serializer):
    """Input validation for creating or updating a Subject via API."""

    name = serializers.CharField(max_length=150)
    exam_date = serializers.DateField(required=False, allow_null=True)
