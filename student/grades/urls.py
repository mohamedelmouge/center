from django.urls import path

from center.access.guards import student_required
from student.grades.views import grades_page


urlpatterns = [
    path("student/grades/", student_required(grades_page), name="student_grades"),
]
