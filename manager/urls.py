from django.urls import path
from .access import management_required
from . import views,accounts

urlpatterns=[
    path("manage/devices/<int:device_id>/target/", management_required(views.device_target), name="device_target"),
    path("manage/", management_required(views.dashboard), name="dashboard"),
    path("manage/attendance/", management_required(views.attendance_page), name="attendance"),
    path("manage/attendance/scan/", management_required(views.attendance_scan), name="attendance_scan"),
    path("manage/attendance/bulk/", management_required(views.attendance_bulk), name="attendance_bulk"),
    path(
        "manage/attendance/<int:pk>/delete/",
        management_required(views.attendance_delete),
        name="attendance_delete",
    ),
    path("manage/students/", management_required(views.students_page), name="students"),
    path("manage/students/new/", management_required(views.student_form), name="student_new"),
    path("manage/students/<int:pk>/edit/", management_required(views.student_form), name="student_edit"),
    path(
        "manage/students/<int:pk>/delete/",
        management_required(views.student_delete),
        name="student_delete",
    ),
    path("manage/assistants/", management_required(views.assistants_page), name="assistants"),
    path(
        "manage/assistants/shift/",
        management_required(views.assistant_shift_start),
        name="assistant_shift_start",
    ),
    path(
        "manage/assistants/notice/",
        management_required(views.assistant_notice),
        name="assistant_notice",
    ),
    path("manage/accounts/", management_required(accounts.accounts_page), name="accounts"),
    path(
        "manage/accounts/assistant/",
        management_required(accounts.assistant_create),
        name="assistant_create",
    ),
    path(
        "manage/accounts/assistant/toggle/",
        management_required(accounts.assistant_toggle),
        name="assistant_toggle",
    ),
    path("manage/accounts/create/", management_required(accounts.account_create), name="account_create"),
    path(
        "manage/accounts/password/",
        management_required(accounts.account_password),
        name="account_password",
    ), 
    path("manage/accounts/toggle/", management_required(accounts.account_toggle), name="account_toggle"),
    path("manage/accounts/delete/", management_required(accounts.account_delete), name="account_delete"),
    path("manage/groups/", management_required(views.groups_page), name="groups"),
    path("manage/groups/new/", management_required(views.group_form), name="group_new"),
    path("manage/groups/<int:pk>/edit/", management_required(views.group_form), name="group_edit"),
    path("manage/groups/<int:pk>/delete/", management_required(views.group_delete), name="group_delete"),
    path("manage/groups/<int:pk>/sheet/", management_required(views.group_sheet), name="group_sheet"),
    path("manage/groups/<int:pk>/mark/", management_required(views.group_mark), name="group_mark"),
    path("manage/groups/<int:pk>/makeup/", management_required(views.group_makeup), name="group_makeup"),
    path(
        "manage/groups/<int:pk>/whatsapp/",
        management_required(views.group_whatsapp),
        name="group_whatsapp",
    ),
    path("manage/exams/", management_required(views.exams_page), name="exams"),
    path("manage/exams/new/", management_required(views.exam_form), name="exam_new"),
    path("manage/exams/<int:pk>/grades/", management_required(views.exam_grades), name="exam_grades"),
    path("manage/exams/<int:pk>/delete/", management_required(views.exam_delete), name="exam_delete"),
    
    
    
    path("manage/cards/", management_required(views.cards_page), name="cards"),
    
    



          
]