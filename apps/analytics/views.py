"""Web views for subject mastery and weak-topic detection."""

from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from apps.analytics.models import TopicMastery
from apps.analytics.services import get_subject_mastery_report, get_weak_topics_report
from apps.curriculum.services import get_subject_for_user


@login_required
def subject_mastery_view(request: HttpRequest, subject_id: int) -> HttpResponse:
    """Display per-topic mastery, classification labels, and weak-topic reasons."""
    subject = get_subject_for_user(request.user, subject_id)
    report = get_subject_mastery_report(request.user, subject)
    weak_topics = get_weak_topics_report(request.user, subject)

    counts = {
        "weak": sum(1 for r in report if r.label == TopicMastery.Label.WEAK),
        "developing": sum(1 for r in report if r.label == TopicMastery.Label.DEVELOPING),
        "strong": sum(1 for r in report if r.label == TopicMastery.Label.STRONG),
        "unclassified": sum(
            1
            for r in report
            if r.label in {TopicMastery.Label.NOT_ASSESSED, TopicMastery.Label.NEEDS_MORE_DATA}
        ),
    }

    return render(
        request,
        "analytics/subject_mastery.html",
        {
            "subject": subject,
            "report": report,
            "weak_topics": weak_topics,
            "counts": counts,
        },
    )
