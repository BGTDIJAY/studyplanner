"""Service layer and pure validation logic for curriculum management."""

import re
from collections.abc import Iterable, Sequence
from datetime import date

from django.db import IntegrityError, transaction
from django.db.models import Max, QuerySet
from django.shortcuts import get_object_or_404

from apps.accounts.models import User
from apps.curriculum.models import Subject, Topic

CONTROL_CHARS_RE = re.compile(r"[\x00-\x1f\x7f]+")


class CurriculumValidationError(ValueError):
    """Raised when curriculum input fails domain validation."""


def sanitize_label(value: str, *, field_name: str, max_length: int) -> str:
    """Strip control characters and whitespace from a user-supplied label."""
    cleaned = CONTROL_CHARS_RE.sub(" ", value).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        raise CurriculumValidationError(f"{field_name} cannot be empty.")
    if len(cleaned) > max_length:
        raise CurriculumValidationError(f"{field_name} must be at most {max_length} characters.")
    return cleaned


def sanitize_optional_label(value: str, *, max_length: int) -> str:
    """Clean an optional text label such as a chapter name."""
    cleaned = CONTROL_CHARS_RE.sub(" ", value).strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    if len(cleaned) > max_length:
        raise CurriculumValidationError(f"Chapter must be at most {max_length} characters.")
    return cleaned


def validate_weightage(weightage: int) -> int:
    """Ensure topic exam weightage is between 1 and 10 inclusive."""
    if not (1 <= weightage <= 10):
        raise CurriculumValidationError("Weightage must be between 1 and 10.")
    return weightage


def would_create_cycle(
    topic_id: int | None,
    prerequisite_ids: Iterable[int],
    adjacency: dict[int, set[int]],
) -> bool:
    """Return True if assigning prerequisite_ids to topic_id introduces a cycle."""
    prereq_set = set(prerequisite_ids)
    if topic_id is None or not prereq_set:
        return False
    if topic_id in prereq_set:
        return True

    visited: set[int] = set()
    stack = list(prereq_set)
    while stack:
        current = stack.pop()
        if current == topic_id:
            return True
        if current in visited:
            continue
        visited.add(current)
        stack.extend(adjacency.get(current, set()) - visited)
    return False


def _subject_adjacency(subject: Subject) -> dict[int, set[int]]:
    """Build {topic_id: {prereq_ids}} mapping for all topics in a subject."""
    adjacency: dict[int, set[int]] = {}
    topics = subject.topics.prefetch_related("prerequisites")
    for topic in topics:
        adjacency[topic.id] = {p.id for p in topic.prerequisites.all()}
    return adjacency


def _validate_prerequisites(
    subject: Subject,
    *,
    topic_id: int | None,
    prerequisite_ids: Sequence[int],
) -> list[Topic]:
    """Validate that prerequisites belong to the same subject and form a DAG."""
    unique_ids = list(dict.fromkeys(prerequisite_ids))
    if not unique_ids:
        return []

    matched = list(Topic.objects.filter(subject=subject, id__in=unique_ids))
    if len(matched) != len(unique_ids):
        raise CurriculumValidationError("All prerequisites must belong to the same subject.")

    adjacency = _subject_adjacency(subject)
    if would_create_cycle(topic_id, unique_ids, adjacency):
        raise CurriculumValidationError(
            "Prerequisite selection would create a circular dependency."
        )
    return matched


def list_subjects_for_user(user: User) -> QuerySet[Subject]:
    """Return subjects owned by user."""
    return Subject.objects.filter(user=user).prefetch_related("topics")


def get_subject_for_user(user: User, subject_id: int) -> Subject:
    """Fetch a subject owned by user or raise Http404."""
    return get_object_or_404(Subject, id=subject_id, user=user)


@transaction.atomic
def create_subject(
    user: User,
    *,
    name: str,
    exam_date: date | None = None,
) -> Subject:
    """Create a new Subject for user."""
    clean_name = sanitize_label(name, field_name="Subject name", max_length=150)
    try:
        return Subject.objects.create(user=user, name=clean_name, exam_date=exam_date)
    except IntegrityError as exc:
        raise CurriculumValidationError("You already have a subject with this name.") from exc


@transaction.atomic
def update_subject(
    subject: Subject,
    *,
    name: str,
    exam_date: date | None = None,
) -> Subject:
    """Update subject metadata."""
    clean_name = sanitize_label(name, field_name="Subject name", max_length=150)
    subject.name = clean_name
    subject.exam_date = exam_date
    try:
        subject.save(update_fields=["name", "exam_date"])
    except IntegrityError as exc:
        raise CurriculumValidationError("You already have a subject with this name.") from exc
    return subject


def delete_subject(subject: Subject) -> None:
    """Delete a subject and all its topics."""
    subject.delete()


def list_topics_for_subject(subject: Subject) -> QuerySet[Topic]:
    """Return ordered topics for a subject."""
    return subject.topics.prefetch_related("prerequisites").order_by("order", "id")


def get_topic_for_user(user: User, subject_id: int, topic_id: int) -> Topic:
    """Fetch a topic owned by user within subject_id or raise Http404."""
    return get_object_or_404(
        Topic.objects.select_related("subject").prefetch_related("prerequisites"),
        id=topic_id,
        subject_id=subject_id,
        subject__user=user,
    )


def _next_topic_order(subject: Subject) -> int:
    """Compute the next sequential order index for a subject's topics."""
    current_max = subject.topics.aggregate(max_order=Max("order"))["max_order"]
    return 1 if current_max is None else int(current_max) + 1


@transaction.atomic
def create_topic(
    subject: Subject,
    *,
    name: str,
    chapter: str = "",
    weightage: int = 5,
    order: int | None = None,
    prerequisite_ids: Sequence[int] = (),
) -> Topic:
    """Create a topic inside subject with validated weightage and prerequisites."""
    clean_name = sanitize_label(name, field_name="Topic name", max_length=200)
    clean_chapter = sanitize_optional_label(chapter, max_length=150)
    valid_weightage = validate_weightage(weightage)
    prereqs = _validate_prerequisites(subject, topic_id=None, prerequisite_ids=prerequisite_ids)
    resolved_order = order if order is not None and order > 0 else _next_topic_order(subject)

    try:
        topic = Topic.objects.create(
            subject=subject,
            name=clean_name,
            chapter=clean_chapter,
            weightage=valid_weightage,
            order=resolved_order,
        )
    except IntegrityError as exc:
        raise CurriculumValidationError(
            "This subject already contains a topic with that name."
        ) from exc

    if prereqs:
        topic.prerequisites.set(prereqs)
    return topic


@transaction.atomic
def bulk_create_topics(
    subject: Subject,
    *,
    lines: Sequence[str],
    default_chapter: str = "",
    default_weightage: int = 5,
) -> list[Topic]:
    """Create multiple ordered topics from non-empty text lines."""
    created: list[Topic] = []
    for raw_line in lines:
        if not raw_line.strip():
            continue
        topic = create_topic(
            subject,
            name=raw_line,
            chapter=default_chapter,
            weightage=default_weightage,
        )
        created.append(topic)
    if not created:
        raise CurriculumValidationError("Enter at least one non-empty topic name.")
    return created


@transaction.atomic
def update_topic(
    topic: Topic,
    *,
    name: str,
    chapter: str = "",
    weightage: int = 5,
    order: int | None = None,
    prerequisite_ids: Sequence[int] = (),
) -> Topic:
    """Update a topic and its validated prerequisites."""
    clean_name = sanitize_label(name, field_name="Topic name", max_length=200)
    clean_chapter = sanitize_optional_label(chapter, max_length=150)
    valid_weightage = validate_weightage(weightage)
    prereqs = _validate_prerequisites(
        topic.subject,
        topic_id=topic.id,
        prerequisite_ids=prerequisite_ids,
    )

    topic.name = clean_name
    topic.chapter = clean_chapter
    topic.weightage = valid_weightage
    if order is not None and order > 0:
        topic.order = order

    try:
        topic.save(update_fields=["name", "chapter", "weightage", "order"])
    except IntegrityError as exc:
        raise CurriculumValidationError(
            "This subject already contains a topic with that name."
        ) from exc

    topic.prerequisites.set(prereqs)
    return topic


def delete_topic(topic: Topic) -> None:
    """Delete a topic from its subject."""
    topic.delete()


@transaction.atomic
def move_topic_order(topic: Topic, *, direction: str) -> None:
    """Swap a topic's order with its immediate neighbor ('up' or 'down')."""
    topics = list(topic.subject.topics.order_by("order", "id"))
    for idx, item in enumerate(topics):
        desired = idx + 1
        if item.order != desired:
            item.order = desired
            item.save(update_fields=["order"])

    index = next((i for i, item in enumerate(topics) if item.id == topic.id), None)
    if index is None:
        return

    swap_index = index - 1 if direction == "up" else index + 1
    if not (0 <= swap_index < len(topics)):
        return

    neighbor = topics[swap_index]
    topics[index].order, neighbor.order = neighbor.order, topics[index].order
    topics[index].save(update_fields=["order"])
    neighbor.save(update_fields=["order"])
