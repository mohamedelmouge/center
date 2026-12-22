"""URLs of assistant."""
from django.urls import include, path

urlpatterns = [
    path("", include("assistant.app.urls")),
]
