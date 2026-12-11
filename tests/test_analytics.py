"""Unit and integration tests for M3 Mastery & Weak-Topic Detection."""

from datetime import UTC, datetime, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.analytics.models import MasteryHistory, TopicMastery
from apps.analytics.services import (
    AnswerSignal,
    apply_recency_decay,
    build_plain_language_reason,
    classify_mastery,
    compute_confidence,
    compute_ema_mastery,
    detect_recurring_gaps,
    evaluate_topic_signals,
)
from apps.quizzes.models import Question, Quiz
from apps.quizzes.services import complete_quiz, create_quiz, submit_answer
from tests.factories import QuestionFactory, SubjectFactory, TopicFactory, UserFactory

pytestmark = pytest.mark.django_db


def test_ema_alpha_by_difficulty_and_fast_guess_discount() -> None:
    """EMA math matches PRD alpha values exactly and discounts fast guesses."""
    # Start from untested (None -> base 0.5)
    m1 = compute_ema_mastery(None, is_correct=True, difficulty="hard")
    assert m1 == pytest.approx(0.65, abs=1e-6)  # 0.5 + 0.30 * (1 - 0.5)

    m2 = compute_ema_mastery(0.5, is_correct=True, difficulty="medium")
    assert m2 == pytest.approx(0.60, abs=1e-6)  # 0.5 + 0.20 * (1 - 0.5)

    m3 = compute_ema_mastery(0.5, is_correct=True, difficulty="easy")
    assert m3 == pytest.approx(0.56, abs=1e-6)  # 0.5 + 0.12 * (1 - 0.5)

    m4 = compute_ema_mastery(0.5, is_correct=False, difficulty="easy")
    assert m4 == pytest.approx(0.35, abs=1e-6)  # 0.5 + 0.30 * (0 - 0.5)

    # Suspiciously fast correct answer (1s < 2s) gets discounted alpha
    m_fast = compute_ema_mastery(0.5, is_correct=True, difficulty="hard", time_taken_sec=1)
    assert m_fast == pytest.approx(0.5 + (0.30 * 0.35) * 0.5, abs=1e-6)


def test_seeded_answer_sequence_exact_mastery_and_labels() -> None:
    """Acceptance: seeded answers match expected mastery values, confidence, and labels."""
    # Sequence on Thermodynamics: 2 correct (easy, medium) and 5 wrong (3 on carnot_efficiency)
    signals = [
        AnswerSignal(is_correct=False, difficulty="medium", concept_tag="carnot_efficiency"),
        AnswerSignal(is_correct=True, difficulty="easy", concept_tag="first_law"),
        AnswerSignal(is_correct=False, difficulty="medium", concept_tag="carnot_efficiency"),
        AnswerSignal(is_correct=True, difficulty="medium", concept_tag="isochoric_work"),
        AnswerSignal(is_correct=False, difficulty="easy", concept_tag="carnot_efficiency"),
        AnswerSignal(is_correct=False, difficulty="hard", concept_tag="specific_heats"),
        AnswerSignal(is_correct=False, difficulty="medium", concept_tag="specific_heats"),
    ]
    # Hand-calculated exact progression from 0.5:
    # 1. 0.5 + 0.20*(0 - 0.5) = 0.40
    # 2. 0.40 + 0.12*(1 - 0.40) = 0.472
    # 3. 0.472 + 0.20*(0 - 0.472) = 0.3776
    # 4. 0.3776 + 0.20*(1 - 0.3776) = 0.50208
    # 5. 0.50208 + 0.30*(0 - 0.50208) = 0.351456
    # 6. 0.351456 + 0.30*(0 - 0.351456) = 0.2460192 -> 0.246019
    # 7. 0.246019 + 0.20*(0 - 0.246019) = 0.1968152 -> 0.196815
    mastery, attempts, correct, confidence, label, gaps = evaluate_topic_signals(signals)
    assert mastery == pytest.approx(0.196815, abs=1e-5)
    assert attempts == 7
    assert correct == 2
    assert confidence == 1.0
    assert label == TopicMastery.Label.WEAK
    assert gaps == ["carnot_efficiency"]

    reason = build_plain_language_reason(
        topic_name="Thermodynamics",
        attempts=attempts,
        correct_count=correct,
        label=label,
        recurring_gaps=gaps,
    )
    assert "You got 2 of 7 Thermodynamics questions right" in reason
    assert "Recurring gap: carnot_efficiency" in reason


def test_confidence_boundaries_and_needs_more_data_rule() -> None:
    """Topics with <3 attempts are marked 'needs_more_data', never 'weak'."""
    assert compute_confidence(0) == 0.0
    assert compute_confidence(2) == 0.4
    assert compute_confidence(5) == 1.0
    assert compute_confidence(9) == 1.0

    assert classify_mastery(None, 0) == TopicMastery.Label.NOT_ASSESSED
    assert classify_mastery(0.10, 2) == TopicMastery.Label.NEEDS_MORE_DATA
    assert classify_mastery(0.49, 3) == TopicMastery.Label.WEAK
    assert classify_mastery(0.50, 3) == TopicMastery.Label.DEVELOPING
    assert classify_mastery(0.75, 3) == TopicMastery.Label.DEVELOPING
    assert classify_mastery(0.76, 3) == TopicMastery.Label.STRONG


def test_recency_decay_after_14_days() -> None:
    """Mastery stays unchanged up to 14 inactive days, then decays 2%/day toward 0.5."""
    last = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)

    same, applied_14 = apply_recency_decay(
        0.90, last_activity_at=last, as_of=last + timedelta(days=14)
    )
    assert same == 0.90
    assert applied_14 is False

    decayed_19, applied_19 = apply_recency_decay(
        0.90, last_activity_at=last, as_of=last + timedelta(days=19)
    )
    expected = 0.5 + (0.90 - 0.5) * (0.98**5)
    assert decayed_19 == pytest.approx(expected, abs=1e-6)
    assert applied_19 is True

    # Also decays upward toward 0.5 if mastery was below 0.5
    decayed_low, _ = apply_recency_decay(
        0.20, last_activity_at=last, as_of=last + timedelta(days=24)
    )
    assert decayed_low > 0.20
    assert decayed_low < 0.50


def test_detect_recurring_gaps() -> None:
    """Concept tags missed 3+ times are surfaced."""
    gaps = detect_recurring_gaps({"gauss_law": 2, "coulombs_law": 3, "capacitors": 4})
    assert gaps == ["capacitors", "coulombs_law"]


def test_quiz_completion_updates_mastery_history_and_targeted_quiz(client) -> None:
    """Completing a quiz updates TopicMastery, records MasteryHistory, and guides targeted quiz."""
    user = UserFactory()
    subject = SubjectFactory(user=user, name="Physics")
    weak_topic = TopicFactory(subject=subject, name="Thermodynamics", order=1)
    strong_topic = TopicFactory(subject=subject, name="Kinematics", order=2)

    for _ in range(4):
        QuestionFactory(
            topic=weak_topic,
            correct_index=1,
            difficulty=Question.Difficulty.MEDIUM,
            concept_tag="carnot_efficiency",
        )
        QuestionFactory(
            topic=strong_topic,
            correct_index=2,
            difficulty=Question.Difficulty.HARD,
            concept_tag="projectile_motion",
        )

    quiz = create_quiz(user, subject=subject, quiz_type=Quiz.QuizType.DIAGNOSTIC, length=8)
    for link in quiz.quiz_questions.select_related("question"):
        q = link.question
        # Miss all Thermodynamics (0 != 1), ace all Kinematics (2 == 2)
        chosen = 0 if q.topic_id == weak_topic.id else 2
        submit_answer(quiz, question_id=q.id, selected_index=chosen, time_taken_sec=10)

    complete_quiz(quiz)

    tm_weak = TopicMastery.objects.get(user=user, topic=weak_topic)
    tm_strong = TopicMastery.objects.get(user=user, topic=strong_topic)
    assert tm_weak.label == TopicMastery.Label.WEAK
    assert tm_weak.attempts == 4
    assert tm_weak.correct_count == 0
    assert tm_strong.label == TopicMastery.Label.STRONG
    assert tm_strong.attempts == 4
    assert tm_strong.correct_count == 4
    assert MasteryHistory.objects.filter(user=user).count() == 2

    # Targeted quiz should now focus on the Weak topic
    targeted = create_quiz(user, subject=subject, quiz_type=Quiz.QuizType.TARGETED, length=4)
    targeted_topic_ids = {
        lq.question.topic_id for lq in targeted.quiz_questions.select_related("question")
    }
    assert targeted_topic_ids == {weak_topic.id}

    # Check web mastery page renders plain-language reason & recurring gap
    client.force_login(user)
    resp = client.get(reverse("analytics:subject_mastery", args=[subject.id]))
    assert resp.status_code == 200
    assert b"You got 0 of 4 Thermodynamics questions right" in resp.content
    assert b"Recurring gap: carnot_efficiency" in resp.content


def test_api_mastery_and_weak_topics_endpoints_and_isolation() -> None:
    """API returns mastery/weak-topics with reasons and enforces strict user isolation."""
    alice = UserFactory()
    bob = UserFactory()
    subject = SubjectFactory(user=alice, name="Physics")
    t1 = TopicFactory(subject=subject, name="Optics", order=1)
    t2 = TopicFactory(subject=subject, name="Waves", order=2)

    TopicMastery.objects.create(
        user=alice,
        topic=t1,
        mastery=0.30,
        attempts=5,
        correct_count=1,
        confidence=1.0,
        label=TopicMastery.Label.WEAK,
        last_activity_at=timezone.now(),
    )
    TopicMastery.objects.create(
        user=alice,
        topic=t2,
        mastery=0.85,
        attempts=5,
        correct_count=5,
        confidence=1.0,
        label=TopicMastery.Label.STRONG,
        last_activity_at=timezone.now(),
    )

    api = APIClient()
    api.force_authenticate(user=alice)

    mastery_resp = api.get(f"/api/subjects/{subject.id}/mastery/")
    assert mastery_resp.status_code == 200
    assert len(mastery_resp.data) == 2
    assert mastery_resp.data[0]["label"] == "weak"
    assert "You got 1 of 5 Optics questions right" in mastery_resp.data[0]["reason"]

    weak_resp = api.get(f"/api/subjects/{subject.id}/weak-topics/")
    assert weak_resp.status_code == 200
    assert [row["topic_name"] for row in weak_resp.data] == ["Optics"]

    # Bob cannot access Alice's mastery or weak-topics endpoints
    bob_api = APIClient()
    bob_api.force_authenticate(user=bob)
    assert bob_api.get(f"/api/subjects/{subject.id}/mastery/").status_code == 404
    assert bob_api.get(f"/api/subjects/{subject.id}/weak-topics/").status_code == 404
