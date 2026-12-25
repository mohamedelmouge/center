from django.urls import path

from center.access.guards import teacher_required
from teacher.home.views import home


urlpatterns = [
    path("teacher/", teacher_required(home), name="teacher_home"),
]
