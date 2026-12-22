from django.urls import path

from . import views

urlpatterns = [
    path("manage/parents/", views.parents_page, name="parents"),
    path("manage/parents/link/", views.parent_link, name="parent_link"),
    path("manage/parents/unlink/", views.parent_unlink, name="parent_unlink"),
    path("manage/parents/account/", views.parent_account_create, name="parent_account_create"),
]
