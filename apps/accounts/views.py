"""Web views for student authentication and profile management."""

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.forms import LoginForm, ProfileForm, RegisterForm
from apps.accounts.services import authenticate_user, register_user, update_user_profile


def register_view(request: HttpRequest) -> HttpResponse:
    """Register a new student account and sign them in."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = register_user(
            email=form.cleaned_data["email"],
            password=form.cleaned_data["password"],
            name=form.cleaned_data["name"],
            level=form.cleaned_data["level"],
            timezone=form.cleaned_data["timezone"],
        )
        login(request, user)
        messages.success(request, "Welcome! Your study planner account is ready.")
        return redirect("dashboard:home")

    return render(request, "accounts/register.html", {"form": form})


def login_view(request: HttpRequest) -> HttpResponse:
    """Authenticate an existing student via email and password."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = authenticate_user(
            email=form.cleaned_data["email"],
            password=form.cleaned_data["password"],
        )
        if user is not None:
            login(request, user)
            next_url = request.GET.get("next") or "dashboard:home"
            return redirect(next_url)
        form.add_error(None, "Invalid email or password.")

    return render(request, "accounts/login.html", {"form": form})


@require_POST
def logout_view(request: HttpRequest) -> HttpResponse:
    """Log out the current user via POST."""
    logout(request)
    messages.info(request, "You have been signed out.")
    return redirect("accounts:login")


@login_required
def profile_view(request: HttpRequest) -> HttpResponse:
    """View and update the authenticated student's profile."""
    user = request.user
    initial = {"name": user.name, "level": user.level, "timezone": user.timezone}
    form = ProfileForm(request.POST or None, initial=initial)

    if request.method == "POST" and form.is_valid():
        update_user_profile(
            user,
            name=form.cleaned_data["name"],
            level=form.cleaned_data["level"],
            timezone=form.cleaned_data["timezone"],
        )
        messages.success(request, "Profile updated.")
        return redirect("accounts:profile")

    return render(request, "accounts/profile.html", {"form": form})
