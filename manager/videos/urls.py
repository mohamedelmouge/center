from . import views
from django.urls import path

from center.access.guards import management_required
from manager.videos.views import video_add, video_delete, video_toggle, videos_page


urlpatterns = [
    path("manage/videos/", management_required(videos_page), name="videos"),
    path("manage/videos/add/", management_required(video_add), name="video_add"),
    path("manage/videos/<int:pk>/toggle/", management_required(video_toggle), name="video_toggle"),
    path("manage/videos/<int:pk>/delete/", management_required(video_delete), name="video_delete"),
    path("manage/videos/upload/", management_required(views.video_upload), name="video_upload"),
    path("manage/videos/<int:pk>/youtube/", management_required(views.video_to_youtube), name="video_to_youtube"),
]
