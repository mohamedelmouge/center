from django.urls import path

from center.access.guards import management_required
from manager.students.views import student_delete, student_form, students_page


urlpatterns = [
    path("manage/students/", management_required(students_page), name="students"),
    path("manage/students/new/", management_required(student_form), name="student_new"),
    path("manage/students/<int:pk>/edit/", management_required(student_form), name="student_edit"),
    path("manage/students/<int:pk>/delete/", management_required(student_delete), name="student_delete"),
]
