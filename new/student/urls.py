"""URLs of student."""
from django.urls import include, path

urlpatterns = [
    path("", include("student.app.urls")),
    path("", include("student.attendance.urls")),
    path("", include("student.card.urls")),
    path("", include("student.grades.urls")),
    path("", include("student.home.urls")),
    path("", include("student.payments.urls")),
    path("", include("student.videos.urls")),
]
