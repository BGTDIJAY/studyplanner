"""Seed sample MCQ questions from the built-in JSON fixture into matching topics."""

import json
from pathlib import Path
from typing import Any

from django.core.management.base import BaseCommand, CommandParser

from apps.curriculum.models import Topic
from apps.quizzes.models import Question, compute_question_text_hash

DEFAULT_FIXTURE_PATH = Path(__file__).resolve().parents[2] / "fixtures" / "sample_questions.json"


class Command(BaseCommand):
    """Load sample MCQs into matching topics for a student or all matching topics."""

    help = "Seed sample questions from fixtures/sample_questions.json into matching Topics."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--email",
            type=str,
            default="",
            help="Only seed topics belonging to this student email.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        fixture_data = json.loads(DEFAULT_FIXTURE_PATH.read_text(encoding="utf-8"))
        topics = Topic.objects.select_related("subject", "subject__user")
        if options["email"]:
            topics = topics.filter(subject__user__email=options["email"].strip().lower())

        created_count = 0
        for topic in topics:
            questions_for_topic = fixture_data.get(topic.name, [])
            for item in questions_for_topic:
                text_hash = compute_question_text_hash(item["text"])
                _, created = Question.objects.get_or_create(
                    topic=topic,
                    text_hash=text_hash,
                    defaults={
                        "text": item["text"],
                        "options": item["options"],
                        "correct_index": item["correct_index"],
                        "difficulty": item["difficulty"],
                        "concept_tag": item["concept_tag"],
                        "explanation": item["explanation"],
                        "source": Question.Source.SEED,
                    },
                )
                if created:
                    created_count += 1

        self.stdout.write(self.style.SUCCESS(f"Seeded {created_count} sample question(s)."))
