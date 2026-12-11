"""Thin web views for creating, taking, and reviewing quizzes."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.curriculum.services import get_subject_for_user, list_subjects_for_user
from apps.quizzes.forms import QuizStartForm
from apps.quizzes.models import Quiz
from apps.quizzes.services import (
    QuizValidationError,
    complete_quiz,
    create_quiz,
    get_quiz_for_user,
    get_quiz_progress,
    get_quiz_summary,
    submit_answer,
)


@login_required
def quiz_list_view(request: HttpRequest) -> HttpResponse:
    """Show quiz launcher and the student's quiz history."""
    subjects = list_subjects_for_user(request.user)
    selected_subject = None
    subject_param = request.GET.get("subject")
    if subject_param and subject_param.isdigit():
        selected_subject = subjects.filter(id=int(subject_param)).first()
    elif len(subjects) == 1:
        selected_subject = subjects[0]

    form = QuizStartForm(
        user=request.user,
        subject=selected_subject,
        initial={"subject": selected_subject} if selected_subject else None,
    )
    quizzes = Quiz.objects.filter(user=request.user).select_related("subject")
    return render(
        request,
        "quizzes/quiz_list.html",
        {
            "form": form,
            "quizzes": quizzes,
            "subjects": subjects,
            "selected_subject": selected_subject,
        },
    )


@login_required
@require_POST
def quiz_start_view(request: HttpRequest) -> HttpResponse:
    """Create a quiz from posted form options and redirect to the runner."""
    form = QuizStartForm(request.POST, user=request.user)
    if not form.is_valid():
        messages.error(request, "Please select a valid subject, quiz type, and question count.")
        return redirect("quizzes:quiz_list")

    subject = get_subject_for_user(request.user, form.cleaned_data["subject"].id)
    topic_ids = [t.id for t in form.cleaned_data["topics"]]
    try:
        quiz = create_quiz(
            request.user,
            subject=subject,
            quiz_type=form.cleaned_data["quiz_type"],
            topic_ids=topic_ids,
            length=form.cleaned_data["length"],
        )
    except QuizValidationError as exc:
        messages.error(request, str(exc))
        return redirect("quizzes:quiz_list")

    return redirect("quizzes:quiz_take", quiz_id=quiz.id)


@login_required
def quiz_take_view(request: HttpRequest, quiz_id: int) -> HttpResponse:
    """Render one question at a time with a timer and handle answer submission."""
    quiz = get_quiz_for_user(request.user, quiz_id)
    if quiz.status == Quiz.Status.COMPLETED:
        return redirect("quizzes:quiz_results", quiz_id=quiz.id)

    if request.method == "POST":
        raw_qid = request.POST.get("question_id", "")
        raw_selected = request.POST.get("selected_index", "")
        raw_time = request.POST.get("time_taken_sec", "0")
        if raw_qid.isdigit() and raw_selected.isdigit():
            try:
                submit_answer(
                    quiz,
                    question_id=int(raw_qid),
                    selected_index=int(raw_selected),
                    time_taken_sec=int(raw_time) if raw_time.isdigit() else 0,
                )
            except QuizValidationError as exc:
                messages.error(request, str(exc))
        else:
            messages.error(request, "Choose an option before submitting.")
            return redirect("quizzes:quiz_take", quiz_id=quiz.id)

        next_link, _, _ = get_quiz_progress(quiz)
        if next_link is None:
            complete_quiz(quiz)
            return redirect("quizzes:quiz_results", quiz_id=quiz.id)
        return redirect("quizzes:quiz_take", quiz_id=quiz.id)

    next_link, current_step, total_questions = get_quiz_progress(quiz)
    if next_link is None:
        complete_quiz(quiz)
        return redirect("quizzes:quiz_results", quiz_id=quiz.id)

    return render(
        request,
        "quizzes/quiz_take.html",
        {
            "quiz": quiz,
            "question": next_link.question,
            "current_step": current_step,
            "total_questions": total_questions,
            "progress_percent": int(((current_step - 1) / total_questions) * 100),
        },
    )


@login_required
def quiz_results_view(request: HttpRequest, quiz_id: int) -> HttpResponse:
    """Display quiz score, per-topic breakdown, and answer explanations."""
    quiz = get_quiz_for_user(request.user, quiz_id)
    if quiz.status != Quiz.Status.COMPLETED:
        complete_quiz(quiz)
        quiz.refresh_from_db()

    summary = get_quiz_summary(quiz)
    links = list(
        quiz.quiz_questions.select_related("question", "question__topic").order_by("order", "id")
    )
    answers_by_qid = {a.question_id: a for a in quiz.answers.all()}

    review_items = []
    for link in links:
        q = link.question
        ans = answers_by_qid.get(q.id)
        selected_idx = ans.selected_index if ans else None
        review_items.append(
            {
                "order": link.order,
                "question": q,
                "selected_index": selected_idx,
                "selected_text": q.options[selected_idx] if selected_idx is not None else None,
                "correct_text": q.options[q.correct_index],
                "is_correct": ans.is_correct if ans else False,
                "time_taken_sec": ans.time_taken_sec if ans else 0,
            }
        )

    return render(
        request,
        "quizzes/quiz_results.html",
        {
            "quiz": quiz,
            "summary": summary,
            "review_items": review_items,
        },
    )
