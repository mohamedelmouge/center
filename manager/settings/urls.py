from django.urls import path

from center.access.guards import management_required
from manager.settings.views import appearance_page, backup, load_demo, settings_page, stage_add, stage_delete, wipe


urlpatterns = [
    path("manage/settings/", management_required(settings_page), name="settings"),
    path("manage/settings/appearance/", management_required(appearance_page), name="appearance"),
    path("manage/settings/stage/", management_required(stage_add), name="stage_add"),
    path("manage/settings/stage/<int:pk>/delete/", management_required(stage_delete), name="stage_delete"),
    path("manage/settings/backup/", management_required(backup), name="backup"),
    path("manage/settings/demo/", management_required(load_demo), name="load_demo"),
    path("manage/settings/wipe/", management_required(wipe), name="wipe"),
]
