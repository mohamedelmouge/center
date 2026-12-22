from django.urls import path

from center.access.guards import student_required
from student.home.views import home


urlpatterns = [
    path("student/", student_required(home), name="student_home"),
]
