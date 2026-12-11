"""Django settings for studyplanner."""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    CELERY_TASK_ALWAYS_EAGER=(bool, True),
    FAKE_LLM=(bool, False),
)

env_file = BASE_DIR / ".env"
if env_file.exists():
    environ.Env.read_env(env_file)

SECRET_KEY = env(
    "DJANGO_SECRET_KEY",
    default="django-insecure-dev-only-change-before-production-deployment",
)
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Third-party
    "rest_framework",
    # Local apps
    "apps.accounts",
    "apps.curriculum",
    "apps.quizzes",
    "apps.analytics",
    "apps.planner",
    "apps.llm",
    "apps.dashboard",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASES = {
    "default": env.db(
        "DATABASE_URL",
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
    )
}

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "/"
LOGOUT_REDIRECT_URL = "/accounts/login/"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}

# Celery configuration
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://localhost:6379/0")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default="redis://localhost:6379/0")
CELERY_TASK_ALWAYS_EAGER = env("CELERY_TASK_ALWAYS_EAGER")
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"

# Settings-driven tunable configuration (PRD Section 12 #6)
STUDYPLANNER_CONFIG = {
    "ALPHA": {
        "hard": 0.30,
        "medium": 0.20,
        "easy_correct": 0.12,
        "easy_wrong": 0.30,
    },
    "WEAK_THRESHOLD": 0.50,
    "STRONG_THRESHOLD": 0.75,
    "MIN_ATTEMPTS_FOR_LABEL": 3,
    "CONFIDENCE_FULL_ATTEMPTS": 5,
    "DECAY_GRACE_DAYS": 14,
    "DECAY_RATE_PER_DAY": 0.02,
    "DEFAULT_UNTESTED_MASTERY": 0.50,
    "RECURRING_GAP_MISS_THRESHOLD": 3,
    "FAST_GUESS_SECONDS": 2,
    "FAST_GUESS_ALPHA_MULTIPLIER": 0.35,
    "BUFFER_RATIO": 0.15,
    "FINAL_REVISION_DAYS": 2,
    "MIN_BLOCK_MINUTES": 25,
    "MAX_BLOCK_MINUTES": 45,
    "SPACED_REPETITION_DAYS": [1, 3, 7, 14],
    "FAKE_LLM": env("FAKE_LLM"),
    "LLM_PROVIDER": env("LLM_PROVIDER", default="anthropic"),
    "LLM_MODEL": env("LLM_MODEL", default="claude-3-5-sonnet-latest"),
    "LLM_API_KEY": env("LLM_API_KEY", default=""),
    "LLM_MONTHLY_TOKEN_BUDGET": env.int("LLM_MONTHLY_TOKEN_BUDGET", default=250000),
}
