"""Root URLs: every area is mounted here, one line per app."""
from django.conf import settings
from django.conf.urls.static import static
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
    path("", include("printing.urls")),
    path("", include("report.urls")),
    path("", include("student.urls")),
    path("", include("teacher.urls")),
    path("", include("video.urls")),
]

if settings.DEBUG:                      # the center's logo, served by the dev server
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
