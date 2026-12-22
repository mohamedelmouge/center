urlpatterns=[
    path("manage/teachers/", management_required(views.teachers_page), name="teachers"),
    path("manage/teachers/new/", management_required(views.teacher_form), name="teacher_new"),
    path("manage/teachers/<int:pk>/edit/", management_required(views.teacher_form), name="teacher_edit"),
    path(
        "manage/teachers/<int:pk>/delete/",
        management_required(views.teacher_delete),
        name="teacher_delete",
    ),
]