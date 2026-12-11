"""Admin registration for quiz models."""

from django.contrib import admin

from apps.quizzes.models import Question, Quiz, QuizAnswer, QuizQuestion


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    """Admin configuration for Question bank."""

    list_display = ("short_text", "topic", "difficulty", "concept_tag", "source", "is_active")
    list_filter = ("difficulty", "source", "is_active")
    search_fields = ("text", "concept_tag", "topic__name")

    @admin.display(description="Question")
    def short_text(self, obj: Question) -> str:
        return obj.text[:70]


class QuizQuestionInline(admin.TabularInline):
    """Inline ordered questions for Quiz admin."""

    model = QuizQuestion
    extra = 0


class QuizAnswerInline(admin.TabularInline):
    """Inline answers for Quiz admin."""

    model = QuizAnswer
    extra = 0
    readonly_fields = ("question", "selected_index", "is_correct", "time_taken_sec", "answered_at")


@admin.register(Quiz)
class QuizAdmin(admin.ModelAdmin):
    """Admin configuration for Quiz."""

    list_display = ("id", "user", "subject", "type", "status", "score", "started_at")
    list_filter = ("type", "status")
    search_fields = ("user__email", "subject__name")
    inlines = [QuizQuestionInline, QuizAnswerInline]
