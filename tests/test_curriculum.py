"""Tests for M1 Curriculum: models, services, cycle detection, web UI, and DRF API."""

from datetime import date

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.curriculum.models import Subject, Topic
from apps.curriculum.services import (
    CurriculumValidationError,
    bulk_create_topics,
    create_subject,
    create_topic,
    move_topic_order,
    sanitize_label,
    update_topic,
    validate_weightage,
    would_create_cycle,
)
from tests.factories import SubjectFactory, TopicFactory, UserFactory

pytestmark = pytest.mark.django_db


def test_pure_validation_and_cycle_detection() -> None:
    """Pure helpers validate labels, weightage bounds, and dependency cycles."""
    assert sanitize_label("  Laws\tof\nMotion  ", field_name="Topic", max_length=50) == (
        "Laws of Motion"
    )
    with pytest.raises(CurriculumValidationError):
        sanitize_label("   ", field_name="Topic", max_length=50)

    assert validate_weightage(1) == 1
    assert validate_weightage(10) == 10
    with pytest.raises(CurriculumValidationError):
        validate_weightage(11)

    # Adjacency: 2 -> {1}, 3 -> {2} (3 depends on 2, which depends on 1)
    adjacency = {1: set(), 2: {1}, 3: {2}}
    assert would_create_cycle(1, [1], adjacency) is True
    assert would_create_cycle(1, [3], adjacency) is True
    assert would_create_cycle(3, [1], adjacency) is False


def test_create_subject_and_at_least_three_topics_manually() -> None:
    """Acceptance: Student can create a subject with >=3 ordered topics via service/web."""
    user = UserFactory()
    subject = create_subject(user, name="Physics", exam_date=date(2027, 3, 15))
    created = bulk_create_topics(
        subject,
        lines=["Kinematics", "Laws of Motion", "Thermodynamics"],
        default_chapter="Mechanics & Heat",
        default_weightage=7,
    )
    assert len(created) == 3
    assert [t.order for t in created] == [1, 2, 3]
    assert all(t.weightage == 7 for t in created)

    # Move Thermodynamics up one position
    move_topic_order(created[2], direction="up")
    ordered_names = list(subject.topics.order_by("order").values_list("name", flat=True))
    assert ordered_names == ["Kinematics", "Thermodynamics", "Laws of Motion"]


def test_prerequisite_cross_subject_and_cycle_rejected() -> None:
    """Prerequisites must belong to the same subject and cannot form a cycle."""
    user = UserFactory()
    physics = SubjectFactory(user=user, name="Physics")
    chemistry = SubjectFactory(user=user, name="Chemistry")

    t1 = create_topic(physics, name="Kinematics", weightage=6)
    t2 = create_topic(physics, name="Dynamics", weightage=8, prerequisite_ids=[t1.id])
    chem_topic = create_topic(chemistry, name="Atomic Structure")

    # Cross-subject prerequisite fails
    with pytest.raises(CurriculumValidationError):
        create_topic(physics, name="Work & Energy", prerequisite_ids=[chem_topic.id])

    # Cycle (t1 depending on t2) fails
    with pytest.raises(CurriculumValidationError):
        update_topic(t1, name="Kinematics", weightage=6, prerequisite_ids=[t2.id])


def test_web_curriculum_crud_and_user_isolation(client) -> None:
    """Web UI lets a student CRUD subjects/topics while blocking other users."""
    alice = UserFactory()
    bob = UserFactory()
    bobs_subject = SubjectFactory(user=bob, name="Bob Biology")
    bobs_topic = TopicFactory(subject=bobs_subject, name="Genetics")

    client.force_login(alice)

    # Alice cannot view, edit, or delete Bob's subject or topic
    assert (
        client.get(reverse("curriculum:subject_detail", args=[bobs_subject.id])).status_code == 404
    )
    assert (
        client.post(
            reverse("curriculum:subject_delete", args=[bobs_subject.id]),
        ).status_code
        == 404
    )
    assert (
        client.get(
            reverse("curriculum:topic_edit", args=[bobs_subject.id, bobs_topic.id])
        ).status_code
        == 404
    )

    # Alice creates a subject and adds 3 topics via web forms
    create_resp = client.post(
        reverse("curriculum:subject_create"),
        data={"name": "Mathematics", "exam_date": "2027-02-20"},
    )
    assert create_resp.status_code == 302
    math = Subject.objects.get(user=alice, name="Mathematics")

    bulk_resp = client.post(
        reverse("curriculum:topic_bulk_create", args=[math.id]),
        data={
            "chapter": "Calculus",
            "weightage": 8,
            "topics_text": "Limits\nDerivatives\nIntegrals",
        },
    )
    assert bulk_resp.status_code == 302
    assert math.topics.count() == 3

    # Edit topic with prerequisite
    limits = math.topics.get(name="Limits")
    derivatives = math.topics.get(name="Derivatives")
    edit_resp = client.post(
        reverse("curriculum:topic_edit", args=[math.id, derivatives.id]),
        data={
            "name": "Derivatives",
            "chapter": "Differential Calculus",
            "weightage": 9,
            "prerequisites": [limits.id],
        },
    )
    assert edit_resp.status_code == 302
    derivatives.refresh_from_db()
    assert derivatives.weightage == 9
    assert list(derivatives.prerequisites.values_list("id", flat=True)) == [limits.id]

    # Delete a topic
    del_topic_resp = client.post(
        reverse("curriculum:topic_delete", args=[math.id, limits.id]),
    )
    assert del_topic_resp.status_code == 302
    assert not Topic.objects.filter(id=limits.id).exists()


def test_api_curriculum_endpoints_and_isolation() -> None:
    """DRF curriculum endpoints enforce auth and strict per-user isolation."""
    api = APIClient()
    assert api.get("/api/subjects/").status_code == 403

    alice = UserFactory()
    bob = UserFactory()
    bobs_subject = SubjectFactory(user=bob, name="History")

    api.force_authenticate(user=alice)

    # Create subject
    sub_resp = api.post(
        "/api/subjects/",
        data={"name": "Chemistry", "exam_date": "2027-04-01"},
        format="json",
    )
    assert sub_resp.status_code == 201
    subject_id = sub_resp.data["id"]

    # List returns only Alice's subjects
    list_resp = api.get("/api/subjects/")
    assert list_resp.status_code == 200
    assert [s["name"] for s in list_resp.data] == ["Chemistry"]

    # Bob's subject is inaccessible
    assert api.get(f"/api/subjects/{bobs_subject.id}/").status_code == 404
    assert (
        api.post(
            f"/api/subjects/{bobs_subject.id}/topics/",
            data={"name": "Hacked Topic"},
            format="json",
        ).status_code
        == 404
    )

    # Create 3 topics via API
    t1 = api.post(
        f"/api/subjects/{subject_id}/topics/",
        data={"name": "Atomic Structure", "chapter": "Physical", "weightage": 6},
        format="json",
    )
    t2 = api.post(
        f"/api/subjects/{subject_id}/topics/",
        data={
            "name": "Chemical Bonding",
            "chapter": "Inorganic",
            "weightage": 9,
            "prerequisite_ids": [t1.data["id"]],
        },
        format="json",
    )
    t3 = api.post(
        f"/api/subjects/{subject_id}/topics/",
        data={"name": "Thermodynamics", "chapter": "Physical", "weightage": 8},
        format="json",
    )
    assert t1.status_code == 201
    assert t2.status_code == 201
    assert t3.status_code == 201

    # Invalid cycle via PATCH returns 400
    cycle_patch = api.patch(
        f"/api/subjects/{subject_id}/topics/{t1.data['id']}/",
        data={"prerequisite_ids": [t2.data["id"]]},
        format="json",
    )
    assert cycle_patch.status_code == 400

    # Delete topic and subject
    assert api.delete(f"/api/subjects/{subject_id}/topics/{t3.data['id']}/").status_code == 204
    assert api.delete(f"/api/subjects/{subject_id}/").status_code == 204
    assert not Subject.objects.filter(id=subject_id).exists()
