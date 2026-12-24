from . import announcements as announcements_views
from django.urls import path

from student.app.attendance import attendance
from student.app.auth import login, logout, ping
from student.app.card import card
from student.app.exams import exam_answer, exam_start, exam_state, exam_submit, exams
from student.app.grades import grades
from student.app.home import home
from student.app.payments import payments
from student.app.sync import sync_snapshot
from student.app.videos import videos


urlpatterns = [
    path("api/ping/", ping, name="api_ping"),
    path("api/login/", login, name="api_login"),
    path("api/logout/", logout, name="api_logout"),
    path("api/home/", home, name="api_home"),
    path("api/sync/", sync_snapshot, name="api_sync_snapshot"),
    path("api/attendance/", attendance, name="api_attendance"),
    path("api/grades/", grades, name="api_grades"),
    path("api/payments/", payments, name="api_payments"),
    path("api/card/", card, name="api_card"),
    path("api/videos/", videos, name="api_videos"),
    path("api/announcements/", announcements_views.announcements, name="api_announcements"),
    path("api/announcements/read/", announcements_views.announcement_read, name="api_announcement_read"),
    path("api/exams/", exams, name="api_exams"),
    path("api/exams/<int:pk>/start/", exam_start, name="api_exam_start"),
    path("api/exams/<int:pk>/state/", exam_state, name="api_exam_state"),
    path("api/exams/<int:pk>/answer/", exam_answer, name="api_exam_answer"),
    path("api/exams/<int:pk>/submit/", exam_submit, name="api_exam_submit"),
]
