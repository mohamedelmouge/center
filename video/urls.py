from django.urls import path

from . import views

urlpatterns = [
    path("play/<int:pk>/<str:token>/", views.play, name="video_play"),
    path("thumb/<int:pk>/<str:token>/", views.thumb, name="video_thumb"),
]
