from django.urls import path

from center.access.guards import management_required
from manager.teachers.views import (
    teacher_account_create,
    teacher_account_delete,
    teacher_account_reset,
    teacher_account_toggle,
    teacher_delete,
    teacher_form,
    teacher_logout_everywhere,
    teachers_page,
)


urlpatterns = [
    path("manage/teachers/", management_required(teachers_page), name="teachers"),
    path("manage/teachers/new/", management_required(teacher_form), name="teacher_new"),
    path("manage/teachers/<int:pk>/edit/", management_required(teacher_form), name="teacher_edit"),
    path("manage/teachers/<int:pk>/delete/", management_required(teacher_delete), name="teacher_delete"),
    path("manage/teachers/<int:pk>/account/", management_required(teacher_account_create), name="teacher_account_create"),
    path("manage/teachers/<int:pk>/account/reset/", management_required(teacher_account_reset), name="teacher_account_reset"),
    path("manage/teachers/<int:pk>/account/toggle/", management_required(teacher_account_toggle), name="teacher_account_toggle"),
    path("manage/teachers/<int:pk>/account/logout/", management_required(teacher_logout_everywhere), name="teacher_account_logout"),
    path("manage/teachers/<int:pk>/account/delete/", management_required(teacher_account_delete), name="teacher_account_delete"),
]
