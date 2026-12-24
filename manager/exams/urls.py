from django.urls import path

from center.access.guards import management_required
from manager.exams.bank import bank, question_delete, question_form
from manager.exams.builder import builder, remove_question
from manager.exams.results import attempt_detail, results
from manager.exams.views import exam_delete, exam_form, exam_grades, exams_page


urlpatterns = [
    path("manage/exams/", management_required(exams_page), name="exams"),
    path("manage/exams/new/", management_required(exam_form), name="exam_new"),
    path("manage/exams/<int:pk>/grades/", management_required(exam_grades), name="exam_grades"),
    path("manage/exams/<int:pk>/delete/", management_required(exam_delete), name="exam_delete"),
    path("manage/exams/<int:pk>/paper/", management_required(builder), name="exam_builder"),
    path("manage/exams/<int:pk>/paper/<int:question_pk>/remove/", management_required(remove_question), name="exam_paper_remove"),
    path("manage/exams/<int:pk>/results/", management_required(results), name="exam_results"),
    path("manage/exams/attempt/<int:pk>/", management_required(attempt_detail), name="exam_attempt"),
    path("manage/questions/", management_required(bank), name="question_bank"),
    path("manage/questions/new/", management_required(question_form), name="question_new"),
    path("manage/questions/<int:pk>/", management_required(question_form), name="question_edit"),
    path("manage/questions/<int:pk>/delete/", management_required(question_delete), name="question_delete"),
]
