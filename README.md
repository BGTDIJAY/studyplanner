# Personalized Study Planner with Weak-Topic Detection

A Django 5 + DRF + Celery + Tailwind/HTMX web application that diagnoses a student's weak topics from quiz performance, generates targeted practice questions, and builds an adaptive deterministic revision schedule before exam day.

## Stack

- **Backend:** Python 3.11+, Django 5, Django REST Framework
- **Database:** PostgreSQL (SQLite fallback for local development)
- **Async Jobs:** Celery + Redis (eager mode supported locally)
- **Frontend:** Django Templates + HTMX + Tailwind CSS
- **Tooling:** `uv`, `pytest`, `pytest-django`, `factory_boy`, `ruff`, `black`

## Local Setup (with `uv`)

```bash
cp .env.example .env
uv sync
uv run python manage.py migrate
uv run python manage.py runserver
```

## Docker Compose Setup

```bash
cp .env.example .env
docker compose up --build
```

Services started: `web`, `db` (PostgreSQL 16), `redis` (Redis 7), `worker` (Celery).

## Environment Variables

| Variable | Default | Description |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | dev-only fallback | Django cryptographic secret key |
| `DJANGO_DEBUG` | `False` | Enable Django debug mode (`True` for local dev) |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated allowed hosts |
| `DATABASE_URL` | `sqlite:///db.sqlite3` | PostgreSQL connection URL (optional locally) |
| `CELERY_BROKER_URL` | `redis://localhost:6379/0` | Redis broker URL |
| `CELERY_RESULT_BACKEND` | `redis://localhost:6379/0` | Redis result backend URL |
| `CELERY_TASK_ALWAYS_EAGER` | `True` | Execute Celery tasks synchronously in local dev/tests |
| `FAKE_LLM` | `False` (`1` in `.env.example`) | Return deterministic canned LLM outputs without external API calls |
| `LLM_PROVIDER` | `anthropic` | LLM provider identifier |
| `LLM_MODEL` | `claude-3-5-sonnet-latest` | Default LLM model name |
| `LLM_API_KEY` | `""` | API key for the configured LLM provider |
| `LLM_MONTHLY_TOKEN_BUDGET` | `250000` | Monthly per-user token budget |

## Quality & Tests

```bash
uv run ruff check .
uv run black --check .
uv run pytest
```
