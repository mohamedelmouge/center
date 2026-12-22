from django.urls import path

from . import views

urlpatterns = [
    path("parent/", views.page, name="parent_home"),
]
