"""Root URLs: every area is mounted here, one line per app."""
from django.urls import include, path

urlpatterns = [
    path("", include("api.urls")),
    path("", include("assistant.urls")),
    path("", include("attendance.urls")),
    path("", include("barcode.urls")),
    path("", include("center.urls")),
    path("", include("exam.urls")),
    path("", include("groupe.urls")),
    path("", include("manager.urls")),
    path("", include("money.urls")),
    path("", include("parent.urls")),
    path("", include("payment.urls")),
    path("", include("report.urls")),
    path("", include("student.urls")),
    path("", include("teacher.urls")),
    path("", include("video.urls")),
]
