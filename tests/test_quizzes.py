"""Tests for M2 Quiz Engine: models, pure services, seed command, web UI, and DRF API."""

import time

import pytest
from django.core.management import call_command
from django.urls import reverse
from rest_framework.test import APIClient

from apps.quizzes.models import Question, Quiz
from apps.quizzes.services import (
    QuestionResultRow,
    QuizValidationError,
    compute_quiz_summary,
    create_quiz,
    select_even_question_ids,
    submit_answer,
)
from tests.factories import QuestionFactory, SubjectFactory, TopicFactory, UserFactory

pytestmark = pytest.mark.django_db


def test_pure_even_selection_and_summary_computation() -> None:
    """Pure helpers distribute questions evenly and compute per-topic breakdowns."""
    selected = select_even_question_ids(
        {1: [11, 12, 13, 14], 2: [21, 22], 3: [31, 32, 33]},
        length=6,
    )
    assert selected == [11, 21, 31, 12, 22, 32]

    summary = compute_quiz_summary(
        [
            QuestionResultRow(
                topic_id=1, topic_name="Kinematics", is_answered=True, is_correct=True
            ),
            QuestionResultRow(
                topic_id=1, topic_name="Kinematics", is_answered=True, is_correct=False
            ),
            QuestionResultRow(
                topic_id=2, topic_name="Thermodynamics", is_answered=True, is_correct=True
            ),
        ]
    )
    assert summary.total_questions == 3
    assert summary.correct_count == 2
    assert summary.score_percent == 66.7
    assert [(b.topic_name, b.correct, b.total) for b in summary.topic_breakdowns] == [
        ("Kinematics", 1, 2),
        ("Thermodynamics", 1, 1),
    ]


def test_seed_questions_command_and_text_hash_dedup() -> None:
    """Seed command populates sample questions idempotently for matching topics."""
    user = UserFactory(email="seedstudent@example.com")
    subject = SubjectFactory(user=user, name="Physics")
    kinematics = TopicFactory(subject=subject, name="Kinematics", order=1)
    thermo = TopicFactory(subject=subject, name="Thermodynamics", order=2)

    call_command("seed_questions", email="seedstudent@example.com")
    assert Question.objects.filter(topic=kinematics).count() == 5
    assert Question.objects.filter(topic=thermo).count() == 5

    # Running a second time is idempotent
    call_command("seed_questions", email="seedstudent@example.com")
    assert Question.objects.filter(topic__subject=subject).count() == 10


def test_diagnostic_custom_and_targeted_quiz_creation() -> None:
    """Diagnostic covers topics evenly; custom respects topic filter; inactive excluded."""
    user = UserFactory()
    subject = SubjectFactory(user=user)
    t1 = TopicFactory(subject=subject, name="T1", order=1)
    t2 = TopicFactory(subject=subject, name="T2", order=2)
    for _ in range(4):
        QuestionFactory(topic=t1)
        QuestionFactory(topic=t2)
    QuestionFactory(topic=t1, is_active=False)

    diag = create_quiz(user, subject=subject, quiz_type=Quiz.QuizType.DIAGNOSTIC, length=6)
    diag_topics = [lq.question.topic_id for lq in diag.quiz_questions.select_related("question")]
    assert diag_topics.count(t1.id) == 3
    assert diag_topics.count(t2.id) == 3

    custom = create_quiz(
        user, subject=subject, quiz_type=Quiz.QuizType.CUSTOM, topic_ids=[t2.id], length=3
    )
    assert all(
        lq.question.topic_id == t2.id for lq in custom.quiz_questions.select_related("question")
    )

    with pytest.raises(QuizValidationError):
        create_quiz(user, subject=subject, quiz_type=Quiz.QuizType.CUSTOM, topic_ids=[], length=5)


def test_web_10_question_quiz_flow_and_performance(client) -> None:
    """Acceptance: student completes 10-question quiz and views per-topic breakdown <2s."""
    user = UserFactory()
    subject = SubjectFactory(user=user, name="Physics")
    t1 = TopicFactory(subject=subject, name="Kinematics", order=1)
    t2 = TopicFactory(subject=subject, name="Thermodynamics", order=2)
    for _ in range(5):
        QuestionFactory(topic=t1, correct_index=1)
        QuestionFactory(topic=t2, correct_index=2)

    client.force_login(user)

    start_resp = client.post(
        reverse("quizzes:quiz_start"),
        data={"subject": subject.id, "quiz_type": "diagnostic", "length": 10},
    )
    assert start_resp.status_code == 302
    quiz = Quiz.objects.get(user=user)
    assert quiz.quiz_questions.count() == 10

    t0 = time.monotonic()
    ordered_questions = [lq.question for lq in quiz.quiz_questions.select_related("question")]
    for idx, question in enumerate(ordered_questions):
        # Answer all Kinematics right (1), Thermodynamics wrong (0 != 2)
        chosen = 1 if question.topic_id == t1.id else 0
        take_resp = client.post(
            reverse("quizzes:quiz_take", args=[quiz.id]),
            data={"question_id": question.id, "selected_index": chosen, "time_taken_sec": 8},
        )
        assert take_resp.status_code == 302
        if idx < 9:
            assert reverse("quizzes:quiz_take", args=[quiz.id]) in take_resp.url
        else:
            assert reverse("quizzes:quiz_results", args=[quiz.id]) in take_resp.url

    results_resp = client.get(reverse("quizzes:quiz_results", args=[quiz.id]))
    elapsed = time.monotonic() - t0

    assert results_resp.status_code == 200
    assert elapsed < 2.0
    assert b"50.0%" in results_resp.content
    assert b"Kinematics" in results_resp.content
    assert b"Thermodynamics" in results_resp.content
    assert b"Explanation:" in results_resp.content


def test_api_quiz_hides_answers_until_completed_and_isolates_users() -> None:
    """API hides correct_index/explanation until completion and isolates across users."""
    alice = UserFactory()
    bob = UserFactory()
    subject = SubjectFactory(user=alice, name="Chemistry")
    topic = TopicFactory(subject=subject, name="Atomic Structure")
    for _ in range(3):
        QuestionFactory(topic=topic, correct_index=2)

    api = APIClient()
    api.force_authenticate(user=alice)

    create_resp = api.post(
        "/api/quizzes/",
        data={"subject_id": subject.id, "type": "diagnostic", "length": 3},
        format="json",
    )
    assert create_resp.status_code == 201
    quiz_id = create_resp.data["id"]

    # Answers must NOT be revealed while quiz is in progress
    fetch_resp = api.get(f"/api/quizzes/{quiz_id}/")
    assert fetch_resp.status_code == 200
    for q_payload in fetch_resp.data["questions"]:
        assert "correct_index" not in q_payload
        assert "explanation" not in q_payload

    # Bob cannot read, answer, or create quizzes for Alice
    bob_api = APIClient()
    bob_api.force_authenticate(user=bob)
    assert bob_api.get(f"/api/quizzes/{quiz_id}/").status_code == 404
    assert (
        bob_api.post(
            "/api/quizzes/",
            data={"subject_id": subject.id, "type": "diagnostic", "length": 3},
            format="json",
        ).status_code
        == 404
    )

    # Alice answers 2 of 3 correctly and completes
    for idx, q_payload in enumerate(fetch_resp.data["questions"]):
        ans_resp = api.post(
            f"/api/quizzes/{quiz_id}/answers/",
            data={
                "question_id": q_payload["id"],
                "selected_index": 2 if idx < 2 else 0,
                "time_taken_sec": 5,
            },
            format="json",
        )
        assert ans_resp.status_code == 201

    complete_resp = api.post(f"/api/quizzes/{quiz_id}/complete/")
    assert complete_resp.status_code == 200
    assert complete_resp.data["status"] == Quiz.Status.COMPLETED
    assert complete_resp.data["score"] == 66.7
    assert complete_resp.data["summary"]["correct_count"] == 2
    assert "correct_index" in complete_resp.data["questions"][0]
    assert "explanation" in complete_resp.data["questions"][0]

    # Submitting after completion fails
    quiz = Quiz.objects.get(id=quiz_id)
    with pytest.raises(QuizValidationError):
        submit_answer(quiz, question_id=fetch_resp.data["questions"][0]["id"], selected_index=1)
