"""DRF API views for curriculum Subject and Topic CRUD."""

from rest_framework import permissions, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.curriculum.serializers import (
    SubjectInputSerializer,
    SubjectSerializer,
    TopicInputSerializer,
    TopicSerializer,
)
from apps.curriculum.services import (
    CurriculumValidationError,
    create_subject,
    create_topic,
    delete_subject,
    delete_topic,
    get_subject_for_user,
    get_topic_for_user,
    list_subjects_for_user,
    list_topics_for_subject,
    update_subject,
    update_topic,
)


class SubjectListCreateAPIView(APIView):
    """GET/POST /api/subjects/ — List or create subjects for the current student."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request: Request) -> Response:
        """List all subjects owned by the authenticated student."""
        subjects = list_subjects_for_user(request.user)
        return Response(SubjectSerializer(subjects, many=True).data)

    def post(self, request: Request) -> Response:
        """Create a new subject for the authenticated student."""
        serializer = SubjectInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            subject = create_subject(
                request.user,
                name=serializer.validated_data["name"],
                exam_date=serializer.validated_data.get("exam_date"),
            )
        except CurriculumValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SubjectSerializer(subject).data, status=status.HTTP_201_CREATED)


class SubjectDetailAPIView(APIView):
    """GET/PATCH/DELETE /api/subjects/{id}/ — Manage a single subject."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request: Request, subject_id: int) -> Response:
        """Retrieve a single subject owned by the student."""
        subject = get_subject_for_user(request.user, subject_id)
        return Response(SubjectSerializer(subject).data)

    def patch(self, request: Request, subject_id: int) -> Response:
        """Update subject metadata."""
        subject = get_subject_for_user(request.user, subject_id)
        serializer = SubjectInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            updated = update_subject(
                subject,
                name=serializer.validated_data.get("name", subject.name),
                exam_date=serializer.validated_data.get("exam_date", subject.exam_date),
            )
        except CurriculumValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(SubjectSerializer(updated).data)

    def delete(self, request: Request, subject_id: int) -> Response:
        """Delete a subject owned by the student."""
        subject = get_subject_for_user(request.user, subject_id)
        delete_subject(subject)
        return Response(status=status.HTTP_204_NO_CONTENT)


class TopicListCreateAPIView(APIView):
    """GET/POST /api/subjects/{id}/topics/ — List or create topics for a subject."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request: Request, subject_id: int) -> Response:
        """List ordered topics for an owned subject."""
        subject = get_subject_for_user(request.user, subject_id)
        topics = list_topics_for_subject(subject)
        return Response(TopicSerializer(topics, many=True).data)

    def post(self, request: Request, subject_id: int) -> Response:
        """Create a topic inside an owned subject."""
        subject = get_subject_for_user(request.user, subject_id)
        serializer = TopicInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            topic = create_topic(
                subject,
                name=serializer.validated_data["name"],
                chapter=serializer.validated_data.get("chapter", ""),
                weightage=serializer.validated_data.get("weightage", 5),
                order=serializer.validated_data.get("order"),
                prerequisite_ids=serializer.validated_data.get("prerequisite_ids", []),
            )
        except CurriculumValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(TopicSerializer(topic).data, status=status.HTTP_201_CREATED)


class TopicDetailAPIView(APIView):
    """GET/PATCH/DELETE /api/subjects/{id}/topics/{topic_id}/ — Manage a single topic."""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request: Request, subject_id: int, topic_id: int) -> Response:
        """Retrieve a topic owned by the student."""
        topic = get_topic_for_user(request.user, subject_id, topic_id)
        return Response(TopicSerializer(topic).data)

    def patch(self, request: Request, subject_id: int, topic_id: int) -> Response:
        """Update a topic and its validated prerequisites."""
        topic = get_topic_for_user(request.user, subject_id, topic_id)
        serializer = TopicInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        existing_prereqs = list(topic.prerequisites.values_list("id", flat=True))
        try:
            updated = update_topic(
                topic,
                name=serializer.validated_data.get("name", topic.name),
                chapter=serializer.validated_data.get("chapter", topic.chapter),
                weightage=serializer.validated_data.get("weightage", topic.weightage),
                order=serializer.validated_data.get("order"),
                prerequisite_ids=serializer.validated_data.get(
                    "prerequisite_ids", existing_prereqs
                ),
            )
        except CurriculumValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(TopicSerializer(updated).data)

    def delete(self, request: Request, subject_id: int, topic_id: int) -> Response:
        """Delete a topic owned by the student."""
        topic = get_topic_for_user(request.user, subject_id, topic_id)
        delete_topic(topic)
        return Response(status=status.HTTP_204_NO_CONTENT)
