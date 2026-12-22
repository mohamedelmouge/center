from . import views


urlpatterns=[
    path("manage/settings/", management_required(views.settings_page), name="settings"),
    path("manage/settings/stage/", management_required(views.stage_add), name="stage_add"),
    path(
        "manage/settings/stage/<int:pk>/delete/",
        management_required(views.stage_delete),
        name="stage_delete",
    ),
    path("manage/settings/backup/", management_required(views.backup), name="backup"),
    path("manage/settings/demo/", management_required(views.load_demo), name="load_demo"),
    path("manage/settings/wipe/", management_required(views.wipe), name="wipe"),
    path("manage/settings/app/", management_required(views.app_publish), name="app_publish"),
    path(
        "manage/settings/student-app/",
        management_required(views.student_app_publish),
        name="student_app_publish",
    ),
]