from django.urls import path

from . import views

urlpatterns = [
    path("student/videos/", views.page, name="student_videos"),
]
