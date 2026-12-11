"""Forms for account registration, login, and profile management."""

from django import forms
from django.contrib.auth.password_validation import validate_password

from apps.accounts.models import User
from apps.accounts.services import COMMON_TIMEZONES, is_valid_timezone, normalize_email

INPUT_CLASSES = (
    "mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm "
    "text-slate-900 shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-2 "
    "focus:ring-indigo-500/20"
)

TIMEZONE_CHOICES: list[tuple[str, str]] = [(tz, tz) for tz in COMMON_TIMEZONES]


class RegisterForm(forms.Form):
    """Student registration form."""

    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": INPUT_CLASSES, "placeholder": "aarav@example.com"})
    )
    name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"class": INPUT_CLASSES, "placeholder": "Aarav Sharma"}),
    )
    level = forms.ChoiceField(
        choices=User.EducationLevel.choices,
        initial=User.EducationLevel.CLASS_11_12,
        widget=forms.Select(attrs={"class": INPUT_CLASSES}),
    )
    timezone = forms.ChoiceField(
        choices=TIMEZONE_CHOICES,
        initial="Asia/Kolkata",
        widget=forms.Select(attrs={"class": INPUT_CLASSES}),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": INPUT_CLASSES, "placeholder": "••••••••"})
    )
    password_confirm = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput(attrs={"class": INPUT_CLASSES, "placeholder": "••••••••"}),
    )

    def clean_email(self) -> str:
        """Normalize email and ensure uniqueness."""
        email = normalize_email(self.cleaned_data["email"])
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_timezone(self) -> str:
        """Ensure timezone is valid."""
        tz = self.cleaned_data["timezone"]
        if not is_valid_timezone(tz):
            raise forms.ValidationError("Select a valid timezone.")
        return tz

    def clean(self) -> dict:
        """Validate password strength and confirmation match."""
        cleaned = super().clean() or {}
        password = cleaned.get("password")
        password_confirm = cleaned.get("password_confirm")
        if password and password_confirm and password != password_confirm:
            self.add_error("password_confirm", "Passwords do not match.")
        if password:
            validate_password(password)
        return cleaned


class LoginForm(forms.Form):
    """Student login form."""

    email = forms.EmailField(
        widget=forms.EmailInput(attrs={"class": INPUT_CLASSES, "placeholder": "aarav@example.com"})
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"class": INPUT_CLASSES, "placeholder": "••••••••"})
    )


class ProfileForm(forms.Form):
    """Profile update form for authenticated students."""

    name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"class": INPUT_CLASSES}),
    )
    level = forms.ChoiceField(
        choices=User.EducationLevel.choices,
        widget=forms.Select(attrs={"class": INPUT_CLASSES}),
    )
    timezone = forms.ChoiceField(
        choices=TIMEZONE_CHOICES,
        widget=forms.Select(attrs={"class": INPUT_CLASSES}),
    )
