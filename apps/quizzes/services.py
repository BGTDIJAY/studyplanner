"""Pure quiz selection/scoring logic and ORM service functions."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from apps.accounts.models import User
from apps.analytics.models import TopicMastery
from apps.analytics.services import update_mastery_for_quiz
from apps.curriculum.models import Subject, Topic
from apps.quizzes.models import Question, Quiz, QuizAnswer, QuizQuestion


class QuizValidationError(ValueError):
    """Raised when quiz creation or submission violates domain rules."""


@dataclass(frozen=True)
class TopicBreakdown:
    """Aggregated performance for a single topic inside a quiz."""

    topic_id: int
    topic_name: str
    total: int
    correct: int
    accuracy_percent: float


@dataclass(frozen=True)
class QuizSummary:
    """Overall score and per-topic breakdown for a quiz."""

    total_questions: int
    answered_count: int
    correct_count: int
    score_percent: float
    topic_breakdowns: list[TopicBreakdown]


@dataclass(frozen=True)
class QuestionResultRow:
    """Detailed item for the quiz results view."""

    topic_id: int
    topic_name: str
    is_answered: bool
    is_correct: bool


def select_even_question_ids(
    topic_to_question_ids: dict[int, list[int]],
    length: int,
) -> list[int]:
    """Round-robin pick up to `length` question IDs evenly across topics."""
    if length <= 0:
        return []

    queues = {tid: list(qids) for tid, qids in topic_to_question_ids.items() if qids}
    selected: list[int] = []
    topic_order = list(queues.keys())

    while len(selected) < length and queues:
        next_round: list[int] = []
        for tid in topic_order:
            qids = queues.get(tid)
            if not qids:
                continue
            selected.append(qids.pop(0))
            if qids:
                next_round.append(tid)
            else:
                queues.pop(tid, None)
            if len(selected) >= length:
                break
        topic_order = next_round

    return selected


def compute_quiz_summary(rows: Sequence[QuestionResultRow]) -> QuizSummary:
    """Pure computation of overall score and per-topic breakdown."""
    total = len(rows)
    if total == 0:
        return QuizSummary(
            total_questions=0,
            answered_count=0,
            correct_count=0,
            score_percent=0.0,
            topic_breakdowns=[],
        )

    answered = sum(1 for r in rows if r.is_answered)
    correct = sum(1 for r in rows if r.is_correct)
    score_percent = round((correct / total) * 100.0, 1)

    grouped: dict[int, list[QuestionResultRow]] = defaultdict(list)
    for row in rows:
        grouped[row.topic_id].append(row)

    breakdowns: list[TopicBreakdown] = []
    for topic_id, topic_rows in grouped.items():
        t_total = len(topic_rows)
        t_correct = sum(1 for r in topic_rows if r.is_correct)
        acc = round((t_correct / t_total) * 100.0, 1) if t_total else 0.0
        breakdowns.append(
            TopicBreakdown(
                topic_id=topic_id,
                topic_name=topic_rows[0].topic_name,
                total=t_total,
                correct=t_correct,
                accuracy_percent=acc,
            )
        )

    return QuizSummary(
        total_questions=total,
        answered_count=answered,
        correct_count=correct,
        score_percent=score_percent,
        topic_breakdowns=breakdowns,
    )


def get_quiz_for_user(user: User, quiz_id: int) -> Quiz:
    """Fetch a quiz owned by user or raise Http404."""
    return get_object_or_404(
        Quiz.objects.select_related("subject"),
        id=quiz_id,
        user=user,
    )


def _rank_targeted_topics(user: User, topics: list[Topic]) -> list[Topic]:
    """Focus on weak topics first, falling back to lowest mastery topics."""
    default_mastery = float(settings.STUDYPLANNER_CONFIG["DEFAULT_UNTESTED_MASTERY"])
    masteries = {tm.topic_id: tm for tm in TopicMastery.objects.filter(user=user, topic__in=topics)}

    def sort_key(topic: Topic) -> tuple[int, float, int, int]:
        tm = masteries.get(topic.id)
        if tm is None or tm.mastery is None:
            return (1, default_mastery, -topic.weightage, topic.order)
        tier = 0 if tm.label == TopicMastery.Label.WEAK else 1
        return (tier, tm.mastery, -topic.weightage, topic.order)

    ranked = sorted(topics, key=sort_key)
    weak_only = [
        t for t in ranked if t.id in masteries and masteries[t.id].label == TopicMastery.Label.WEAK
    ]
    if weak_only and Question.objects.filter(topic__in=weak_only, is_active=True).exists():
        return weak_only
    return ranked


@transaction.atomic
def create_quiz(
    user: User,
    *,
    subject: Subject,
    quiz_type: str = Quiz.QuizType.DIAGNOSTIC,
    topic_ids: Sequence[int] | None = None,
    length: int = 10,
) -> Quiz:
    """Create a Quiz populated from active bank questions for the selected topics."""
    if quiz_type not in Quiz.QuizType.values:
        raise QuizValidationError("Invalid quiz type.")
    if not (1 <= length <= 50):
        raise QuizValidationError("Quiz length must be between 1 and 50 questions.")

    all_topics = list(subject.topics.order_by("order", "id"))
    if not all_topics:
        raise QuizValidationError("Add at least one topic to this subject before taking a quiz.")

    if quiz_type == Quiz.QuizType.CUSTOM:
        if not topic_ids:
            raise QuizValidationError("Select at least one topic for a custom quiz.")
        selected_set = set(topic_ids)
        target_topics = [t for t in all_topics if t.id in selected_set]
        if not target_topics:
            raise QuizValidationError("Selected topics do not belong to this subject.")
    elif quiz_type == Quiz.QuizType.TARGETED:
        target_topics = _rank_targeted_topics(user, all_topics)
    else:
        target_topics = all_topics

    topic_questions: dict[int, list[int]] = {t.id: [] for t in target_topics}
    active_questions = (
        Question.objects.filter(topic__in=target_topics, is_active=True)
        .order_by("topic__order", "id")
        .values_list("id", "topic_id")
    )
    for q_id, t_id in active_questions:
        topic_questions[t_id].append(q_id)

    chosen_ids = select_even_question_ids(topic_questions, length)
    if not chosen_ids:
        raise QuizValidationError(
            "No active questions exist in the question bank for the selected topics yet."
        )

    quiz = Quiz.objects.create(user=user, subject=subject, type=quiz_type)
    QuizQuestion.objects.bulk_create(
        [
            QuizQuestion(quiz=quiz, question_id=q_id, order=idx)
            for idx, q_id in enumerate(chosen_ids, start=1)
        ]
    )
    return quiz


@transaction.atomic
def submit_answer(
    quiz: Quiz,
    *,
    question_id: int,
    selected_index: int,
    time_taken_sec: int = 0,
) -> QuizAnswer:
    """Record or update an answer for a question inside an in-progress quiz."""
    if quiz.status == Quiz.Status.COMPLETED:
        raise QuizValidationError("This quiz has already been completed.")
    if not (0 <= selected_index <= 3):
        raise QuizValidationError("Selected option index must be between 0 and 3.")

    link = quiz.quiz_questions.select_related("question").filter(question_id=question_id).first()
    if link is None:
        raise QuizValidationError("Question does not belong to this quiz.")

    question = link.question
    is_correct = selected_index == question.correct_index
    clean_time = max(0, int(time_taken_sec))

    answer, _ = QuizAnswer.objects.update_or_create(
        quiz=quiz,
        question=question,
        defaults={
            "selected_index": selected_index,
            "is_correct": is_correct,
            "time_taken_sec": clean_time,
        },
    )
    return answer


def get_quiz_summary(quiz: Quiz) -> QuizSummary:
    """Build QuizSummary from the quiz's ordered questions and recorded answers."""
    links = list(
        quiz.quiz_questions.select_related("question", "question__topic").order_by("order", "id")
    )
    answers_by_qid = {ans.question_id: ans for ans in quiz.answers.all()}
    rows = [
        QuestionResultRow(
            topic_id=link.question.topic_id,
            topic_name=link.question.topic.name,
            is_answered=link.question_id in answers_by_qid,
            is_correct=(
                answers_by_qid[link.question_id].is_correct
                if link.question_id in answers_by_qid
                else False
            ),
        )
        for link in links
    ]
    return compute_quiz_summary(rows)


@transaction.atomic
def complete_quiz(quiz: Quiz) -> QuizSummary:
    """Finalize a quiz, persist its percentage score, update mastery, and return summary."""
    summary = get_quiz_summary(quiz)
    if quiz.status != Quiz.Status.COMPLETED:
        quiz.status = Quiz.Status.COMPLETED
        quiz.completed_at = timezone.now()
        quiz.score = summary.score_percent
        quiz.save(update_fields=["status", "completed_at", "score"])
        update_mastery_for_quiz(quiz)
    return summary


def get_quiz_progress(quiz: Quiz) -> tuple[QuizQuestion | None, int, int]:
    """Return (next_unanswered_link, current_step_number, total_questions)."""
    links = list(
        quiz.quiz_questions.select_related("question", "question__topic").order_by("order", "id")
    )
    answered_ids = set(quiz.answers.values_list("question_id", flat=True))
    total = len(links)
    for idx, link in enumerate(links, start=1):
        if link.question_id not in answered_ids:
            return link, idx, total
    return None, total, total
