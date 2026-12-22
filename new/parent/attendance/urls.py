from django.urls import path

from . import views

urlpatterns = [
    path("parent/attendance/", views.page, name="parent_attendance"),
]
