from django.urls import path

from center.access.guards import management_required
from manager.attendance.views import attendance_bulk, attendance_delete, attendance_page, attendance_scan, group_makeup, group_mark, group_sheet, group_whatsapp


urlpatterns = [
    path("manage/attendance/", management_required(attendance_page), name="attendance"),
    path("manage/attendance/scan/", management_required(attendance_scan), name="attendance_scan"),
    path("manage/attendance/bulk/", management_required(attendance_bulk), name="attendance_bulk"),
    path("manage/attendance/<int:pk>/delete/", management_required(attendance_delete), name="attendance_delete"),
    path("manage/groups/<int:pk>/sheet/", management_required(group_sheet), name="group_sheet"),
    path("manage/groups/<int:pk>/mark/", management_required(group_mark), name="group_mark"),
    path("manage/groups/<int:pk>/makeup/", management_required(group_makeup), name="group_makeup"),
    path("manage/groups/<int:pk>/whatsapp/", management_required(group_whatsapp), name="group_whatsapp"),
]
