from django.urls import path

from . import views

urlpatterns = [
    path("parent/notices/", views.page, name="parent_notices"),
]
