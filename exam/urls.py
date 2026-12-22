


urlpatterns=[
    path("manage/exams/", management_required(views.exams_page), name="exams"),
    path("manage/exams/new/", management_required(views.exam_form), name="exam_new"),
    path("manage/exams/<int:pk>/grades/", management_required(views.exam_grades), name="exam_grades"),
    path("manage/exams/<int:pk>/delete/", management_required(views.exam_delete), name="exam_delete"),
]