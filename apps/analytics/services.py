"""Deterministic weak-topic detection, mastery EMA math, decay, and reporting."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from django.conf import settings
from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from apps.accounts.models import User
from apps.analytics.models import MasteryHistory, TopicMastery
from apps.curriculum.models import Subject
from apps.quizzes.models import Quiz, QuizAnswer


@dataclass(frozen=True)
class MasteryConfig:
    """Settings-driven constants for mastery calculation and weak-topic detection."""

    alpha_hard: float
    alpha_medium: float
    alpha_easy_correct: float
    alpha_easy_wrong: float
    weak_threshold: float
    strong_threshold: float
    min_attempts_for_label: int
    confidence_full_attempts: int
    decay_grace_days: int
    decay_rate_per_day: float
    default_untested_mastery: float
    recurring_gap_miss_threshold: int
    fast_guess_seconds: int
    fast_guess_alpha_multiplier: float

    @classmethod
    def from_settings(cls) -> "MasteryConfig":
        """Build MasteryConfig from Django's STUDYPLANNER_CONFIG setting."""
        cfg = settings.STUDYPLANNER_CONFIG
        alpha = cfg["ALPHA"]
        return cls(
            alpha_hard=float(alpha["hard"]),
            alpha_medium=float(alpha["medium"]),
            alpha_easy_correct=float(alpha["easy_correct"]),
            alpha_easy_wrong=float(alpha["easy_wrong"]),
            weak_threshold=float(cfg["WEAK_THRESHOLD"]),
            strong_threshold=float(cfg["STRONG_THRESHOLD"]),
            min_attempts_for_label=int(cfg["MIN_ATTEMPTS_FOR_LABEL"]),
            confidence_full_attempts=int(cfg["CONFIDENCE_FULL_ATTEMPTS"]),
            decay_grace_days=int(cfg["DECAY_GRACE_DAYS"]),
            decay_rate_per_day=float(cfg["DECAY_RATE_PER_DAY"]),
            default_untested_mastery=float(cfg["DEFAULT_UNTESTED_MASTERY"]),
            recurring_gap_miss_threshold=int(cfg["RECURRING_GAP_MISS_THRESHOLD"]),
            fast_guess_seconds=int(cfg.get("FAST_GUESS_SECONDS", 2)),
            fast_guess_alpha_multiplier=float(cfg.get("FAST_GUESS_ALPHA_MULTIPLIER", 0.35)),
        )


@dataclass(frozen=True)
class AnswerSignal:
    """Pure input representing one answered question for a topic."""

    is_correct: bool
    difficulty: str
    time_taken_sec: int | None = None
    concept_tag: str = "general"


@dataclass(frozen=True)
class TopicMasteryReport:
    """Explainable mastery report row for a single Topic."""

    topic_id: int
    topic_name: str
    chapter: str
    weightage: int
    mastery: float | None
    effective_mastery: float
    attempts: int
    correct_count: int
    confidence: float
    label: str
    label_display: str
    recurring_gaps: list[str]
    reason: str
    last_activity_at: datetime | None


LABEL_DISPLAY_MAP: dict[str, str] = {
    TopicMastery.Label.NOT_ASSESSED: "Not assessed",
    TopicMastery.Label.NEEDS_MORE_DATA: "Needs more data",
    TopicMastery.Label.WEAK: "Weak",
    TopicMastery.Label.DEVELOPING: "Developing",
    TopicMastery.Label.STRONG: "Strong",
}


def get_alpha(
    difficulty: str,
    is_correct: bool,
    *,
    time_taken_sec: int | None = None,
    config: MasteryConfig | None = None,
) -> float:
    """Return EMA learning rate alpha based on question difficulty, outcome, and timing."""
    cfg = config or MasteryConfig.from_settings()
    if difficulty == "hard":
        alpha = cfg.alpha_hard
    elif difficulty == "easy":
        alpha = cfg.alpha_easy_correct if is_correct else cfg.alpha_easy_wrong
    else:
        alpha = cfg.alpha_medium

    if time_taken_sec is not None and 0 < time_taken_sec < cfg.fast_guess_seconds:
        alpha *= cfg.fast_guess_alpha_multiplier
    return alpha


def compute_ema_mastery(
    mastery_old: float | None,
    *,
    is_correct: bool,
    difficulty: str,
    time_taken_sec: int | None = None,
    config: MasteryConfig | None = None,
) -> float:
    """Update mastery score with weighted exponential moving average."""
    cfg = config or MasteryConfig.from_settings()
    base = cfg.default_untested_mastery if mastery_old is None else mastery_old
    alpha = get_alpha(
        difficulty,
        is_correct,
        time_taken_sec=time_taken_sec,
        config=cfg,
    )
    outcome = 1.0 if is_correct else 0.0
    updated = base + alpha * (outcome - base)
    clamped = max(0.0, min(1.0, updated))
    return round(clamped, 6)


def compute_confidence(attempts: int, *, config: MasteryConfig | None = None) -> float:
    """Compute confidence in [0, 1] as min(1, attempts / 5)."""
    cfg = config or MasteryConfig.from_settings()
    if attempts <= 0:
        return 0.0
    return round(min(1.0, attempts / cfg.confidence_full_attempts), 4)


def apply_recency_decay(
    mastery: float | None,
    *,
    last_activity_at: datetime | None,
    as_of: datetime,
    config: MasteryConfig | None = None,
) -> tuple[float | None, bool]:
    """Decay mastery by 2% per day toward 0.5 after 14 inactive days."""
    cfg = config or MasteryConfig.from_settings()
    if mastery is None or last_activity_at is None:
        return mastery, False

    days_inactive = max(0, (as_of - last_activity_at).days)
    if days_inactive <= cfg.decay_grace_days:
        return mastery, False

    decay_days = days_inactive - cfg.decay_grace_days
    target = cfg.default_untested_mastery
    decayed = target + (mastery - target) * ((1.0 - cfg.decay_rate_per_day) ** decay_days)
    return round(max(0.0, min(1.0, decayed)), 6), True


def classify_mastery(
    mastery: float | None,
    attempts: int,
    *,
    config: MasteryConfig | None = None,
) -> str:
    """Classify topic mastery into Not assessed / Needs more data / Weak / Developing / Strong."""
    cfg = config or MasteryConfig.from_settings()
    if attempts <= 0 or mastery is None:
        return TopicMastery.Label.NOT_ASSESSED
    if attempts < cfg.min_attempts_for_label:
        return TopicMastery.Label.NEEDS_MORE_DATA
    if mastery < cfg.weak_threshold:
        return TopicMastery.Label.WEAK
    if mastery <= cfg.strong_threshold:
        return TopicMastery.Label.DEVELOPING
    return TopicMastery.Label.STRONG


def detect_recurring_gaps(
    concept_misses: dict[str, int],
    *,
    config: MasteryConfig | None = None,
) -> list[str]:
    """Return concept tags with >= 3 wrong answers within a topic."""
    cfg = config or MasteryConfig.from_settings()
    return sorted(
        tag
        for tag, misses in concept_misses.items()
        if tag and misses >= cfg.recurring_gap_miss_threshold
    )


def build_plain_language_reason(
    *,
    topic_name: str,
    attempts: int,
    correct_count: int,
    label: str,
    recurring_gaps: Sequence[str] = (),
    decay_applied: bool = False,
    config: MasteryConfig | None = None,
) -> str:
    """Build a human-readable explanation for the topic's mastery classification."""
    cfg = config or MasteryConfig.from_settings()
    if attempts <= 0:
        return f"No {topic_name} questions answered yet."

    plural = "s" if attempts != 1 else ""
    parts = [f"You got {correct_count} of {attempts} {topic_name} question{plural} right"]
    if label == TopicMastery.Label.NEEDS_MORE_DATA:
        remaining = max(1, cfg.min_attempts_for_label - attempts)
        rem_plural = "s" if remaining != 1 else ""
        parts.append(f" (need {remaining} more attempt{rem_plural} to classify)")
    if recurring_gaps:
        gap_text = ", ".join(f"Recurring gap: {tag}" for tag in recurring_gaps)
        parts.append(f"; {gap_text}")
    if decay_applied:
        parts.append(f" (decayed after >{cfg.decay_grace_days} days inactive)")
    return "".join(parts) + "."


def evaluate_topic_signals(
    signals: Sequence[AnswerSignal],
    *,
    initial_mastery: float | None = None,
    initial_attempts: int = 0,
    initial_correct: int = 0,
    config: MasteryConfig | None = None,
) -> tuple[float | None, int, int, float, str, list[str]]:
    """Pure batch evaluation of sequential AnswerSignals for unit testing and reuse."""
    cfg = config or MasteryConfig.from_settings()
    mastery = initial_mastery
    attempts = initial_attempts
    correct_count = initial_correct
    misses_by_tag: dict[str, int] = defaultdict(int)

    for sig in signals:
        mastery = compute_ema_mastery(
            mastery,
            is_correct=sig.is_correct,
            difficulty=sig.difficulty,
            time_taken_sec=sig.time_taken_sec,
            config=cfg,
        )
        attempts += 1
        if sig.is_correct:
            correct_count += 1
        elif sig.concept_tag:
            misses_by_tag[sig.concept_tag] += 1

    confidence = compute_confidence(attempts, config=cfg)
    label = classify_mastery(mastery, attempts, config=cfg)
    gaps = detect_recurring_gaps(misses_by_tag, config=cfg)
    return mastery, attempts, correct_count, confidence, label, gaps


@transaction.atomic
def update_mastery_for_quiz(quiz: Quiz) -> list[TopicMastery]:
    """Update TopicMastery and append MasteryHistory rows for all answers in a quiz."""
    cfg = MasteryConfig.from_settings()
    answers = list(
        quiz.answers.select_related("question", "question__topic").order_by("answered_at", "id")
    )
    if not answers:
        return []

    answers_by_topic: dict[int, list[QuizAnswer]] = defaultdict(list)
    for ans in answers:
        answers_by_topic[ans.question.topic_id].append(ans)

    updated_records: list[TopicMastery] = []
    for topic_answers in answers_by_topic.values():
        topic = topic_answers[0].question.topic
        tm, _ = TopicMastery.objects.select_for_update().get_or_create(
            user=quiz.user,
            topic=topic,
        )

        last_ts = topic_answers[-1].answered_at or timezone.now()
        if tm.mastery is not None and tm.last_activity_at is not None:
            decayed, _ = apply_recency_decay(
                tm.mastery,
                last_activity_at=tm.last_activity_at,
                as_of=topic_answers[0].answered_at or timezone.now(),
                config=cfg,
            )
            tm.mastery = decayed

        for ans in topic_answers:
            tm.mastery = compute_ema_mastery(
                tm.mastery,
                is_correct=ans.is_correct,
                difficulty=ans.question.difficulty,
                time_taken_sec=ans.time_taken_sec,
                config=cfg,
            )
            tm.attempts += 1
            if ans.is_correct:
                tm.correct_count += 1

        tm.confidence = compute_confidence(tm.attempts, config=cfg)
        tm.label = classify_mastery(tm.mastery, tm.attempts, config=cfg)
        tm.last_activity_at = last_ts
        tm.save()

        MasteryHistory.objects.create(
            user=quiz.user,
            topic=topic,
            mastery=tm.mastery if tm.mastery is not None else cfg.default_untested_mastery,
            label=tm.label,
        )
        updated_records.append(tm)

    return updated_records


def _concept_misses_by_topic(user: User, subject: Subject) -> dict[int, dict[str, int]]:
    """Aggregate wrong-answer counts grouped by (topic_id, concept_tag)."""
    rows = (
        QuizAnswer.objects.filter(
            quiz__user=user,
            question__topic__subject=subject,
            is_correct=False,
        )
        .values("question__topic_id", "question__concept_tag")
        .annotate(misses=Count("id"))
    )
    result: dict[int, dict[str, int]] = defaultdict(dict)
    for row in rows:
        result[row["question__topic_id"]][row["question__concept_tag"]] = row["misses"]
    return result


def get_subject_mastery_report(
    user: User,
    subject: Subject,
    *,
    as_of: datetime | None = None,
) -> list[TopicMasteryReport]:
    """Return decay-aware mastery, classification, gaps, and plain reasons for all topics."""
    cfg = MasteryConfig.from_settings()
    now = as_of or timezone.now()
    topics = list(subject.topics.order_by("order", "id"))
    masteries = {
        tm.topic_id: tm for tm in TopicMastery.objects.filter(user=user, topic__subject=subject)
    }
    misses_map = _concept_misses_by_topic(user, subject)

    report: list[TopicMasteryReport] = []
    for topic in topics:
        tm = masteries.get(topic.id)
        if tm is None or tm.attempts == 0:
            gaps = detect_recurring_gaps(misses_map.get(topic.id, {}), config=cfg)
            label = TopicMastery.Label.NOT_ASSESSED
            reason = build_plain_language_reason(
                topic_name=topic.name,
                attempts=0,
                correct_count=0,
                label=label,
                recurring_gaps=gaps,
                config=cfg,
            )
            report.append(
                TopicMasteryReport(
                    topic_id=topic.id,
                    topic_name=topic.name,
                    chapter=topic.chapter,
                    weightage=topic.weightage,
                    mastery=None,
                    effective_mastery=cfg.default_untested_mastery,
                    attempts=0,
                    correct_count=0,
                    confidence=0.0,
                    label=label,
                    label_display=LABEL_DISPLAY_MAP[label],
                    recurring_gaps=gaps,
                    reason=reason,
                    last_activity_at=None,
                )
            )
            continue

        adjusted_mastery, decay_applied = apply_recency_decay(
            tm.mastery,
            last_activity_at=tm.last_activity_at,
            as_of=now,
            config=cfg,
        )
        effective = (
            adjusted_mastery if adjusted_mastery is not None else cfg.default_untested_mastery
        )
        label = classify_mastery(adjusted_mastery, tm.attempts, config=cfg)
        gaps = detect_recurring_gaps(misses_map.get(topic.id, {}), config=cfg)
        reason = build_plain_language_reason(
            topic_name=topic.name,
            attempts=tm.attempts,
            correct_count=tm.correct_count,
            label=label,
            recurring_gaps=gaps,
            decay_applied=decay_applied,
            config=cfg,
        )
        report.append(
            TopicMasteryReport(
                topic_id=topic.id,
                topic_name=topic.name,
                chapter=topic.chapter,
                weightage=topic.weightage,
                mastery=adjusted_mastery,
                effective_mastery=effective,
                attempts=tm.attempts,
                correct_count=tm.correct_count,
                confidence=tm.confidence,
                label=label,
                label_display=LABEL_DISPLAY_MAP[label],
                recurring_gaps=gaps,
                reason=reason,
                last_activity_at=tm.last_activity_at,
            )
        )
    return report


def get_weak_topics_report(
    user: User,
    subject: Subject,
    *,
    as_of: datetime | None = None,
) -> list[TopicMasteryReport]:
    """Return weak topics (and topics with recurring gaps) ordered weakest first."""
    all_rows = get_subject_mastery_report(user, subject, as_of=as_of)
    weak = [
        row for row in all_rows if row.label == TopicMastery.Label.WEAK or bool(row.recurring_gaps)
    ]
    return sorted(weak, key=lambda r: (r.effective_mastery, -r.weightage, r.topic_id))
