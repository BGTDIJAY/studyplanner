"""Factory Boy factories for tests."""

from datetime import date, timedelta

import factory

from apps.accounts.models import User
from apps.curriculum.models import Subject, Topic
from apps.quizzes.models import Question


class UserFactory(factory.django.DjangoModelFactory):
    """Factory for creating student users."""

    class Meta:
        model = User
        skip_postgeneration_save = True

    email = factory.Sequence(lambda n: f"student{n}@example.com")
    name = factory.Faker("name")
    level = User.EducationLevel.CLASS_11_12
    timezone = "Asia/Kolkata"

    @factory.post_generation
    def password(self, create: bool, extracted: str | None, **kwargs: object) -> None:
        raw_password = extracted or "StrongPass123!"
        self.set_password(raw_password)
        if create:
            self.save()


class SubjectFactory(factory.django.DjangoModelFactory):
    """Factory for creating Subject records."""

    class Meta:
        model = Subject

    user = factory.SubFactory(UserFactory)
    name = factory.Sequence(lambda n: f"Subject {n}")
    exam_date = factory.LazyFunction(lambda: date.today() + timedelta(days=45))


class TopicFactory(factory.django.DjangoModelFactory):
    """Factory for creating Topic records."""

    class Meta:
        model = Topic

    subject = factory.SubFactory(SubjectFactory)
    name = factory.Sequence(lambda n: f"Topic {n}")
    chapter = "Chapter 1"
    weightage = 5
    order = factory.Sequence(lambda n: n + 1)


class QuestionFactory(factory.django.DjangoModelFactory):
    """Factory for creating active MCQ Question records."""

    class Meta:
        model = Question

    topic = factory.SubFactory(TopicFactory)
    text = factory.Sequence(lambda n: f"Sample question {n}?")
    options = factory.LazyFunction(lambda: ["Option A", "Option B", "Option C", "Option D"])
    correct_index = 1
    difficulty = Question.Difficulty.MEDIUM
    concept_tag = "core_concept"
    explanation = "Option B is correct because it satisfies the definition."
    source = Question.Source.SEED
    is_active = True
