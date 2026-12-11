# Changelog

## M3 - Mastery and Weak-Topic Detection

- Added `TopicMastery` and `MasteryHistory` models (`apps/analytics/models.py`) with `(user, topic)` uniqueness and index.
- Implemented deterministic pure-Python mastery calculation in `apps/analytics/services.py` (`compute_ema_mastery`, `apply_recency_decay`, `classify_mastery`, `compute_confidence`, `detect_recurring_gaps`, `build_plain_language_reason`), driven by `STUDYPLANNER_CONFIG` constants in `config/settings.py`.
- Integrated `update_mastery_for_quiz` into `complete_quiz` and updated targeted quiz selection to focus on weak topics first.
- Built `/subjects/<id>/mastery/` UI and DRF endpoints `/api/subjects/<id>/mastery/` and `/api/subjects/<id>/weak-topics/`.
- Verified `uv run ruff check .`, `uv run black --check .`, `uv run python manage.py check`, and `uv run pytest` (23 passed).

## M2 - Quiz Engine (No LLM)

- Added `Question`, `Quiz`, `QuizQuestion`, and `QuizAnswer` models (`apps/quizzes/models.py`) with normalized `text_hash` uniqueness per topic and `(topic, difficulty, is_active)` index.
- Added 20-question JSON bank (`apps/quizzes/fixtures/sample_questions.json`) and idempotent `seed_questions` management command (`apps/quizzes/management/commands/seed_questions.py`).
- Implemented pure round-robin topic distribution (`select_even_question_ids`) and breakdown scoring (`compute_quiz_summary`) plus quiz lifecycle services in `apps/quizzes/services.py`.
- Built one-question-per-screen web runner with live timer and keyboard `1–4` shortcuts (`/quizzes/`, `/quizzes/start/`, `/quizzes/<id>/take/`, `/quizzes/<id>/results/`) and DRF endpoints (`/api/quizzes/`, `/api/quizzes/<id>/`, `/api/quizzes/<id>/answers/`, `/api/quizzes/<id>/complete/`).
- Verified `uv run ruff check .`, `uv run black --check .`, `uv run python manage.py check`, and `uv run pytest` (16 passed).

## M1 - Curriculum

- Added `Subject` and `Topic` models (`apps/curriculum/models.py`) with `exam_date`, optional `chapter`, `weightage` (`1–10`, default `5`), `order`, self-referential `prerequisites` M2M, and per-user/per-subject uniqueness constraints.
- Added pure validation and cycle detection (`would_create_cycle`, `sanitize_label`, `validate_weightage`) plus transactional CRUD helpers in `apps/curriculum/services.py`.
- Built thin web CRUD views and Tailwind templates (`/subjects/`, `/subjects/new/`, `/subjects/<id>/`, edit/delete, single & bulk topic entry, ordering controls, prerequisite selection) and updated navbar + dashboard summary.
- Added authenticated, user-scoped DRF endpoints (`/api/subjects/`, `/api/subjects/<id>/`, `/api/subjects/<id>/topics/`, `/api/subjects/<id>/topics/<topic_id>/`).
- Verified `uv run ruff check .`, `uv run black --check .`, `uv run python manage.py check`, and `uv run pytest` (11 passed).

## M0 - Setup

- Initialized Python 3.11+ project with `uv`, Django 5, DRF, Celery/Redis config, `django-environ` settings, and `STUDYPLANNER_CONFIG` tunable constants.
- Created app layout (`accounts`, `curriculum`, `quizzes`, `analytics`, `planner`, `llm`, `dashboard`).
- Implemented custom email-authenticated `User` model (`name`, `level`, `timezone`) with web auth views (`/accounts/register/`, `/accounts/login/`, `/accounts/logout/`, `/accounts/profile/`) and DRF session auth endpoints (`/api/auth/register/`, `/api/auth/login/`, `/api/auth/logout/`, `/api/auth/me/`).
- Added Tailwind/HTMX `base.html`, `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`, `README.md`, and `tests/test_accounts.py` (6 passing tests).
- Verified `uv run ruff check .`, `uv run black --check .`, `uv run python manage.py check`, and `uv run pytest` (6 passed).
