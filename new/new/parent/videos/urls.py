from django.urls import path

from . import views

urlpatterns = [
    path("parent/videos/", views.page, name="parent_videos"),
]
