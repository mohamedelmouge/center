from django.urls import path

from . import views

urlpatterns = [
    path("manage/announcements/", views.announcements_page, name="announcements"),
    path("manage/announcements/save/", views.announcement_save, name="announcement_save"),
    path("manage/announcements/stop/", views.announcement_stop, name="announcement_stop"),
    path("manage/announcements/<int:pk>/readers/", views.announcement_readers, name="announcement_readers"),
]
