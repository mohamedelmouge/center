from django.urls import path

from center.access.guards import management_required
from manager.groups.views import group_delete, group_enroll, group_form, groups_page


urlpatterns = [
    path("manage/groups/", management_required(groups_page), name="groups"),
    path("manage/groups/new/", management_required(group_form), name="group_new"),
    path("manage/groups/<int:pk>/edit/", management_required(group_form), name="group_edit"),
    path("manage/groups/<int:pk>/delete/", management_required(group_delete), name="group_delete"),
    path("manage/groups/<int:pk>/enroll/", management_required(group_enroll), name="group_enroll"),
]
