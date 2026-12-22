"""URLs of parent."""
from django.urls import include, path

urlpatterns = [
    path("", include("parent.home.urls")),
    path("", include("parent.attendance.urls")),
    path("", include("parent.payments.urls")),
    path("", include("parent.grades.urls")),
    path("", include("parent.notices.urls")),
    path("", include("parent.app.urls")),
    path("", include("parent.videos.urls")),
]
