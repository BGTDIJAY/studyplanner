"""Dashboard views."""

from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from apps.curriculum.services import list_subjects_for_user


@login_required
def home_view(request: HttpRequest) -> HttpResponse:
    """Render the authenticated student home view."""
    subjects = list_subjects_for_user(request.user)
    return render(request, "dashboard/home.html", {"subjects": subjects})
