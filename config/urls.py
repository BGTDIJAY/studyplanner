"""Root URL configuration for studyplanner."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.dashboard.urls")),
    path("accounts/", include("apps.accounts.urls")),
    path("subjects/", include("apps.curriculum.urls")),
    path("", include("apps.analytics.urls")),
    path("quizzes/", include("apps.quizzes.urls")),
    path("api/auth/", include("apps.accounts.api_urls")),
    path("api/", include("apps.curriculum.api_urls")),
    path("api/", include("apps.analytics.api_urls")),
    path("api/", include("apps.quizzes.api_urls")),
]
