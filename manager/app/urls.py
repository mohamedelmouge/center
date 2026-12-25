from . import announcements as announcements_views
from . import apps_release as apps_views
from . import devices as devices_views
from . import money as money_views
from . import parents as parents_views
from . import settings as settings_views
from django.urls import path

from manager.app.attendance import attendance_delete, attendance_makeup, attendance_scan, attendance_scan_bulk
from manager.app.auth import login, logout, me, password, ping
from manager.app.dashboard import home
from manager.app.print import create_job, job_file, job_result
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
    path("api/manage/password/", password, name="api_manage_password"),
    path("api/manage/home/", home, name="api_manage_home"),
    path("api/manage/print/jobs/", create_job, name="api_print_job"),
    path("api/manage/print/jobs/<int:pk>/file/", job_file, name="api_print_job_file"),
    path("api/manage/print/jobs/<int:pk>/result/", job_result, name="api_print_job_result"),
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

    # device approval, announcements, parents, money, settings, app publishing
    path("api/manage/devices/", devices_views.devices, name="api_manage_devices"),
    path("api/manage/devices/approve/", devices_views.device_approve, name="api_manage_device_approve"),
    path("api/manage/devices/revoke/", devices_views.device_revoke, name="api_manage_device_revoke"),
    path("api/manage/devices/update/", devices_views.device_update, name="api_manage_device_update"),
    path("api/manage/announcements/", announcements_views.announcements, name="api_manage_announcements"),
    path("api/manage/announcements/save/", announcements_views.announcement_save, name="api_manage_announcement_save"),
    path("api/manage/announcements/stop/", announcements_views.announcement_stop, name="api_manage_announcement_stop"),
    path("api/manage/announcements/readers/", announcements_views.announcement_readers, name="api_manage_announcement_readers"),
    path("api/manage/parents/", parents_views.parents, name="api_manage_parents"),
    path("api/manage/parents/link/", parents_views.parent_link, name="api_manage_parent_link"),
    path("api/manage/parents/unlink/", parents_views.parent_unlink, name="api_manage_parent_unlink"),
    path("api/manage/parents/account/", parents_views.parent_account, name="api_manage_parent_account"),
    path("api/manage/money/", money_views.money, name="api_manage_money"),
    path("api/manage/money/expense/", money_views.expense_add, name="api_manage_expense_add"),
    path("api/manage/money/revenue/", money_views.revenue_add, name="api_manage_revenue_add"),
    path("api/manage/money/expense/delete/", money_views.expense_delete, name="api_manage_expense_delete"),
    path("api/manage/money/revenue/delete/", money_views.revenue_delete, name="api_manage_revenue_delete"),
    path("api/manage/settings/", settings_views.settings, name="api_manage_settings"),
    path("api/manage/settings/save/", settings_views.settings_save, name="api_manage_settings_save"),
    path("api/manage/settings/stage/", settings_views.stage_add, name="api_manage_stage_add"),
    path("api/manage/settings/stage/delete/", settings_views.stage_delete, name="api_manage_stage_delete"),
    path("api/manage/settings/demo/", settings_views.load_demo, name="api_manage_load_demo"),
    path("api/manage/settings/wipe/", settings_views.wipe, name="api_manage_wipe"),
    path("api/manage/releases/", apps_views.releases, name="api_manage_releases"),
    path("api/manage/releases/publish/", apps_views.publish, name="api_manage_publish"),
]
