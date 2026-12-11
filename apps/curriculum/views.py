"""Thin web views for Subject and Topic CRUD."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.curriculum.forms import BulkTopicsForm, SubjectForm, TopicForm
from apps.curriculum.services import (
    CurriculumValidationError,
    bulk_create_topics,
    create_subject,
    create_topic,
    delete_subject,
    delete_topic,
    get_subject_for_user,
    get_topic_for_user,
    list_subjects_for_user,
    list_topics_for_subject,
    move_topic_order,
    update_subject,
    update_topic,
)


@login_required
def subject_list_view(request: HttpRequest) -> HttpResponse:
    """List the current student's subjects."""
    subjects = list_subjects_for_user(request.user)
    return render(request, "curriculum/subject_list.html", {"subjects": subjects})


@login_required
def subject_create_view(request: HttpRequest) -> HttpResponse:
    """Create a new subject."""
    form = SubjectForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            subject = create_subject(
                request.user,
                name=form.cleaned_data["name"],
                exam_date=form.cleaned_data["exam_date"],
            )
            messages.success(request, f"Created subject '{subject.name}'.")
            return redirect("curriculum:subject_detail", subject_id=subject.id)
        except CurriculumValidationError as exc:
            form.add_error(None, str(exc))

    return render(
        request,
        "curriculum/subject_form.html",
        {"form": form, "is_edit": False},
    )


@login_required
def subject_detail_view(request: HttpRequest, subject_id: int) -> HttpResponse:
    """Display a subject and its ordered topics with add/bulk-add forms."""
    subject = get_subject_for_user(request.user, subject_id)
    topics = list_topics_for_subject(subject)
    topic_form = TopicForm(subject=subject)
    bulk_form = BulkTopicsForm()
    return render(
        request,
        "curriculum/subject_detail.html",
        {
            "subject": subject,
            "topics": topics,
            "topic_form": topic_form,
            "bulk_form": bulk_form,
        },
    )


@login_required
def subject_edit_view(request: HttpRequest, subject_id: int) -> HttpResponse:
    """Edit an existing subject owned by the current student."""
    subject = get_subject_for_user(request.user, subject_id)
    form = SubjectForm(
        request.POST or None,
        initial={"name": subject.name, "exam_date": subject.exam_date},
    )
    if request.method == "POST" and form.is_valid():
        try:
            update_subject(
                subject,
                name=form.cleaned_data["name"],
                exam_date=form.cleaned_data["exam_date"],
            )
            messages.success(request, "Subject updated.")
            return redirect("curriculum:subject_detail", subject_id=subject.id)
        except CurriculumValidationError as exc:
            form.add_error(None, str(exc))

    return render(
        request,
        "curriculum/subject_form.html",
        {"form": form, "subject": subject, "is_edit": True},
    )


@login_required
@require_POST
def subject_delete_view(request: HttpRequest, subject_id: int) -> HttpResponse:
    """Delete a subject owned by the current student."""
    subject = get_subject_for_user(request.user, subject_id)
    name = subject.name
    delete_subject(subject)
    messages.info(request, f"Deleted subject '{name}'.")
    return redirect("curriculum:subject_list")


@login_required
@require_POST
def topic_create_view(request: HttpRequest, subject_id: int) -> HttpResponse:
    """Add a single topic to a subject."""
    subject = get_subject_for_user(request.user, subject_id)
    form = TopicForm(request.POST, subject=subject)
    if form.is_valid():
        prereq_ids = [t.id for t in form.cleaned_data["prerequisites"]]
        try:
            topic = create_topic(
                subject,
                name=form.cleaned_data["name"],
                chapter=form.cleaned_data["chapter"],
                weightage=form.cleaned_data["weightage"],
                prerequisite_ids=prereq_ids,
            )
            messages.success(request, f"Added topic '{topic.name}'.")
        except CurriculumValidationError as exc:
            messages.error(request, str(exc))
    else:
        messages.error(request, "Please check the topic fields and try again.")
    return redirect("curriculum:subject_detail", subject_id=subject.id)


@login_required
@require_POST
def topic_bulk_create_view(request: HttpRequest, subject_id: int) -> HttpResponse:
    """Add multiple newline-separated topics to a subject."""
    subject = get_subject_for_user(request.user, subject_id)
    form = BulkTopicsForm(request.POST)
    if form.is_valid():
        lines = form.cleaned_data["topics_text"].splitlines()
        try:
            created = bulk_create_topics(
                subject,
                lines=lines,
                default_chapter=form.cleaned_data["chapter"],
                default_weightage=form.cleaned_data["weightage"],
            )
            messages.success(request, f"Added {len(created)} topic(s).")
        except CurriculumValidationError as exc:
            messages.error(request, str(exc))
    else:
        messages.error(request, "Enter at least one topic and valid weightage (1–10).")
    return redirect("curriculum:subject_detail", subject_id=subject.id)


@login_required
def topic_edit_view(request: HttpRequest, subject_id: int, topic_id: int) -> HttpResponse:
    """Edit a topic and its prerequisites."""
    topic = get_topic_for_user(request.user, subject_id, topic_id)
    form = TopicForm(
        request.POST or None,
        subject=topic.subject,
        exclude_topic_id=topic.id,
        initial={
            "name": topic.name,
            "chapter": topic.chapter,
            "weightage": topic.weightage,
            "prerequisites": topic.prerequisites.all(),
        },
    )
    if request.method == "POST" and form.is_valid():
        prereq_ids = [t.id for t in form.cleaned_data["prerequisites"]]
        try:
            update_topic(
                topic,
                name=form.cleaned_data["name"],
                chapter=form.cleaned_data["chapter"],
                weightage=form.cleaned_data["weightage"],
                prerequisite_ids=prereq_ids,
            )
            messages.success(request, f"Updated topic '{topic.name}'.")
            return redirect("curriculum:subject_detail", subject_id=topic.subject_id)
        except CurriculumValidationError as exc:
            form.add_error(None, str(exc))

    return render(
        request,
        "curriculum/topic_form.html",
        {"form": form, "topic": topic, "subject": topic.subject},
    )


@login_required
@require_POST
def topic_delete_view(request: HttpRequest, subject_id: int, topic_id: int) -> HttpResponse:
    """Delete a topic from a subject."""
    topic = get_topic_for_user(request.user, subject_id, topic_id)
    name = topic.name
    delete_topic(topic)
    messages.info(request, f"Removed topic '{name}'.")
    return redirect("curriculum:subject_detail", subject_id=subject_id)


@login_required
@require_POST
def topic_move_view(request: HttpRequest, subject_id: int, topic_id: int) -> HttpResponse:
    """Move a topic up or down in the subject syllabus order."""
    topic = get_topic_for_user(request.user, subject_id, topic_id)
    direction = request.POST.get("direction", "up")
    if direction in {"up", "down"}:
        move_topic_order(topic, direction=direction)
    return redirect("curriculum:subject_detail", subject_id=subject_id)
