



urlpatterns=[
    path("manage/videos/", management_required(views.videos_page), name="videos"),
    path("manage/videos/add/", management_required(views.video_add), name="video_add"),
    path("manage/videos/<int:pk>/toggle/", management_required(views.video_toggle), name="video_toggle"),
    path("manage/videos/<int:pk>/delete/",management_required(views.video_delete), name="video_delete"),
]