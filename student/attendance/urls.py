from django.urls import path

from center.access.guards import student_required
from student.attendance.views import attendance_page


urlpatterns = [
    path("student/attendance/", student_required(attendance_page), name="student_attendance"),
]
