from django.urls import path

from manager.app.attendance import attendance_delete, attendance_makeup, attendance_scan, attendance_scan_bulk
from manager.app.auth import login, logout, me, ping
from manager.app.dashboard import home
from manager.app.groups import group_detail, group_enroll, group_mark, groups
from manager.app.payments import payment_add, payment_collect, payment_scan, payments
from manager.app.reports import reports
from manager.app.students import student_detail, students
from manager.app.sync import sync_marks, sync_snapshot


urlpatterns = [
    path("api/manage/ping/", ping, name="api_manage_ping"),
    path("api/manage/login/", login, name="api_manage_login"),
    path("api/manage/logout/", logout, name="api_manage_logout"),
    path("api/manage/me/", me, name="api_manage_me"),
    path("api/manage/home/", home, name="api_manage_home"),
    path("api/manage/groups/", groups, name="api_manage_groups"),
    path("api/manage/groups/<int:pk>/", group_detail, name="api_manage_group"),
    path("api/manage/groups/<int:pk>/mark/", group_mark, name="api_manage_group_mark"),
    path("api/manage/groups/<int:pk>/enroll/", group_enroll, name="api_manage_group_enroll"),
    path("api/manage/attendance/scan/", attendance_scan, name="api_manage_scan"),
    path("api/manage/attendance/scan-bulk/", attendance_scan_bulk, name="api_manage_scan_bulk"),
    path("api/manage/attendance/makeup/", attendance_makeup, name="api_manage_makeup"),
    path("api/manage/attendance/<int:pk>/delete/", attendance_delete, name="api_manage_attendance_delete"),
    path("api/manage/sync/", sync_snapshot, name="api_manage_sync"),
    path("api/manage/sync/marks/", sync_marks, name="api_manage_sync_marks"),
    path("api/manage/students/", students, name="api_manage_students"),
    path("api/manage/students/<int:pk>/", student_detail, name="api_manage_student"),
    path("api/manage/payments/", payments, name="api_manage_payments"),
    path("api/manage/payments/collect/", payment_collect, name="api_manage_collect"),
    path("api/manage/payments/scan/", payment_scan, name="api_manage_payment_scan"),
    path("api/manage/payments/add/", payment_add, name="api_manage_payment_add"),
    path("api/manage/reports/", reports, name="api_manage_reports"),
]
