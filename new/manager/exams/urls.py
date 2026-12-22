from django.urls import path

from center.access.guards import management_required
from manager.exams.views import exam_delete, exam_form, exam_grades, exams_page


urlpatterns = [
    path("manage/exams/", management_required(exams_page), name="exams"),
    path("manage/exams/new/", management_required(exam_form), name="exam_new"),
    path("manage/exams/<int:pk>/grades/", management_required(exam_grades), name="exam_grades"),
    path("manage/exams/<int:pk>/delete/", management_required(exam_delete), name="exam_delete"),
]
