from django.urls import path

from teacher.app import auth as views


urlpatterns = [
    path("api/teacher/ping/", views.ping, name="api_teacher_ping"),
    path("api/teacher/login/", views.login, name="api_teacher_login"),
    path("api/teacher/logout/", views.logout, name="api_teacher_logout"),
    path("api/teacher/password/", views.password, name="api_teacher_password"),
    path("api/teacher/", views.home, name="api_teacher_home"),
]
