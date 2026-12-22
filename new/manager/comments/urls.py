from django.urls import path

from . import views

urlpatterns = [
    path("manage/comments/", views.comments_page, name="comments"),
    path("manage/comments/reply/", views.comment_reply, name="comment_reply"),
]
