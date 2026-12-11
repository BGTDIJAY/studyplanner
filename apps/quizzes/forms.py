"""Forms for launching quizzes."""

from django import forms

from apps.accounts.forms import INPUT_CLASSES
from apps.accounts.models import User
from apps.curriculum.models import Subject, Topic
from apps.quizzes.models import Quiz


class QuizStartForm(forms.Form):
    """Form to configure and start a new quiz."""

    subject = forms.ModelChoiceField(
        queryset=Subject.objects.none(),
        widget=forms.Select(attrs={"class": INPUT_CLASSES}),
    )
    quiz_type = forms.ChoiceField(
        choices=Quiz.QuizType.choices,
        initial=Quiz.QuizType.DIAGNOSTIC,
        widget=forms.Select(attrs={"class": INPUT_CLASSES}),
    )
    length = forms.IntegerField(
        min_value=1,
        max_value=50,
        initial=10,
        widget=forms.NumberInput(attrs={"class": INPUT_CLASSES, "min": 1, "max": 50}),
    )
    topics = forms.ModelMultipleChoiceField(
        queryset=Topic.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(
            attrs={"class": "rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"}
        ),
    )

    def __init__(
        self,
        *args: object,
        user: User,
        subject: Subject | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.fields["subject"].queryset = Subject.objects.filter(user=user).order_by("name")
        if subject is not None:
            self.fields["topics"].queryset = subject.topics.order_by("order", "id")
        else:
            self.fields["topics"].queryset = Topic.objects.filter(subject__user=user).order_by(
                "subject__name", "order", "id"
            )
