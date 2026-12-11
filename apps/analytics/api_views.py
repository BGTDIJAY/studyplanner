"""DRF API views for subject mastery and weak-topic detection."""

from dataclasses import asdict

from rest_framework import permissions
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analytics.serializers import TopicMasteryReportSerializer
from apps.analytics.services import get_subject_mastery_report, get_weak_topics_report
from apps.curriculum.services import get_subject_for_user


class SubjectMasteryAPIView(APIView):
    """GET /api/subjects/{id}/mastery/ — Return mastery and labels for every topic."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request: Request, subject_id: int) -> Response:
        """List mastery scores, confidence, labels, and reasons per topic."""
        subject = get_subject_for_user(request.user, subject_id)
        report = [asdict(item) for item in get_subject_mastery_report(request.user, subject)]
        return Response(TopicMasteryReportSerializer(report, many=True).data)


class SubjectWeakTopicsAPIView(APIView):
    """GET /api/subjects/{id}/weak-topics/ — Return weak topics with plain reasons."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request: Request, subject_id: int) -> Response:
        """List detected weak topics (and recurring concept gaps) with reasons."""
        subject = get_subject_for_user(request.user, subject_id)
        weak = [asdict(item) for item in get_weak_topics_report(request.user, subject)]
        return Response(TopicMasteryReportSerializer(weak, many=True).data)
