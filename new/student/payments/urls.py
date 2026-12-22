from django.urls import path

from center.access.guards import student_required
from student.payments.views import payments_page


urlpatterns = [
    path("student/payments/", student_required(payments_page), name="student_payments"),
]
