from django.urls import path

from . import views

urlpatterns = [
    path("parent/grades/", views.page, name="parent_grades"),
]
