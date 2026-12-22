from django.urls import path
from .access import student_required
from . import portal

urlpatterns=[
    path("student/", student_required(portal.home), name="student_home"),
    path("student/attendance/", student_required(portal.attendance_page), name="student_attendance"),
    path("student/grades/", student_required(portal.grades_page), name="student_grades"),
    path("student/payments/", student_required(portal.payments_page), name="student_payments"),
    path("student/card/", student_required(portal.card_page), name="student_card"),
        
]