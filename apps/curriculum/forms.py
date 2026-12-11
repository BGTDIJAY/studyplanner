"""Forms for curriculum Subject and Topic CRUD."""

from django import forms

from apps.accounts.forms import INPUT_CLASSES
from apps.curriculum.models import Subject, Topic


class SubjectForm(forms.Form):
    """Create or edit a study Subject."""

    name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(
            attrs={"class": INPUT_CLASSES, "placeholder": "e.g., Physics — Class 12"}
        ),
    )
    exam_date = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"class": INPUT_CLASSES, "type": "date"}),
    )


class TopicForm(forms.Form):
    """Create or edit a Topic within a Subject."""

    name = forms.CharField(
        max_length=200,
        widget=forms.TextInput(
            attrs={"class": INPUT_CLASSES, "placeholder": "e.g., Thermodynamics"}
        ),
    )
    chapter = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(
            attrs={"class": INPUT_CLASSES, "placeholder": "Optional chapter / unit"}
        ),
    )
    weightage = forms.IntegerField(
        min_value=1,
        max_value=10,
        initial=5,
        widget=forms.NumberInput(attrs={"class": INPUT_CLASSES, "min": 1, "max": 10}),
    )
    prerequisites = forms.ModelMultipleChoiceField(
        queryset=Topic.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(
            attrs={"class": "rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"}
        ),
    )

    def __init__(
        self,
        *args: object,
        subject: Subject | None = None,
        exclude_topic_id: int | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(*args, **kwargs)
        if subject is not None:
            qs = subject.topics.order_by("order", "id")
            if exclude_topic_id is not None:
                qs = qs.exclude(id=exclude_topic_id)
            self.fields["prerequisites"].queryset = qs


class BulkTopicsForm(forms.Form):
    """Quick multi-line topic entry for onboarding a syllabus manually."""

    chapter = forms.CharField(
        max_length=150,
        required=False,
        widget=forms.TextInput(
            attrs={"class": INPUT_CLASSES, "placeholder": "Optional shared chapter"}
        ),
    )
    weightage = forms.IntegerField(
        min_value=1,
        max_value=10,
        initial=5,
        widget=forms.NumberInput(attrs={"class": INPUT_CLASSES, "min": 1, "max": 10}),
    )
    topics_text = forms.CharField(
        label="Topics (one per line)",
        widget=forms.Textarea(
            attrs={
                "class": INPUT_CLASSES,
                "rows": 4,
                "placeholder": "Kinematics\nLaws of Motion\nThermodynamics",
            }
        ),
    )
