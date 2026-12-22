from django.urls import path

from center.access.guards import management_required
from manager.apps.views import app_download, app_latest, app_publish, student_app_download, student_app_latest, student_app_publish


urlpatterns = [
    path("manage/settings/app/", management_required(app_publish), name="app_publish"),
    path("manage/settings/student-app/", management_required(student_app_publish), name="student_app_publish"),
    path("api/student-app/latest/", student_app_latest, name="student_app_latest"),
    path("app/student-app.apk", student_app_download, name="student_app_download"),
    path("api/app/latest/", app_latest, name="app_latest"),
    path("app/manager-app.apk", app_download, name="app_download"),
]
