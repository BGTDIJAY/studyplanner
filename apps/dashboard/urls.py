"""Dashboard URL routes."""

from django.urls import path

from apps.dashboard.views import home_view

app_name = "dashboard"

urlpatterns = [
    path("", home_view, name="home"),
]
