"""URLs of manager."""
from django.urls import include, path

urlpatterns = [
    path("", include("manager.accounts.urls")),
    path("", include("manager.app.urls")),
    path("", include("manager.apps.urls")),
    path("", include("manager.assistants.urls")),
    path("", include("manager.attendance.urls")),
    path("", include("manager.cards.urls")),
    path("", include("manager.dashboard.urls")),
    path("", include("manager.devices.urls")),
    path("", include("manager.exams.urls")),
    path("", include("manager.groups.urls")),
    path("", include("manager.money.urls")),
    path("", include("manager.payments.urls")),
    path("", include("manager.reports.urls")),
    path("", include("manager.settings.urls")),
    path("", include("manager.students.urls")),
    path("", include("manager.teachers.urls")),
    path("", include("manager.videos.urls")),
    path("", include("manager.parents.urls")),
    path("", include("manager.comments.urls")),
    path("", include("manager.announcements.urls")),
]
