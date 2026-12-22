from django.urls import path

from center.access.guards import management_required
from manager.teachers.views import teacher_delete, teacher_form, teachers_page


urlpatterns = [
    path("manage/teachers/", management_required(teachers_page), name="teachers"),
    path("manage/teachers/new/", management_required(teacher_form), name="teacher_new"),
    path("manage/teachers/<int:pk>/edit/", management_required(teacher_form), name="teacher_edit"),
    path("manage/teachers/<int:pk>/delete/", management_required(teacher_delete), name="teacher_delete"),
]
