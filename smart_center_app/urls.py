"""Root URLs: every area is mounted here, one line per app."""
from django.urls import include, path

from smart_center_app import serving

urlpatterns = [
    path("", include("accounts.urls")),
    path("", include("api.urls")),
    path("", include("assistant.urls")),
    path("", include("control.urls")),
    path("", include("hub.app.urls")),
    path("", include("center.urls")),
    path("", include("manager.urls")),
    path("", include("money.urls")),
    path("", include("parent.urls")),
    path("", include("payment.urls")),
    path("", include("printing.urls")),
    path("", include("report.urls")),
    path("", include("student.urls")),
    path("", include("teacher.home.urls")),
    path("", include("teacher.app.urls")),
    path("", include("video.urls")),
]

# The stylesheets and the center's uploaded logo. The program hands them back
# while it is the web server itself, which is how he runs it; in production the
# front server owns the folders and these routes answer 404.
urlpatterns += serving.urls()
