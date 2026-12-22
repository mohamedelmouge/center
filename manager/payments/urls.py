from django.urls import path

from center.access.guards import management_required
from manager.payments.views import payment_add, payment_collect, payment_delete, payments_page


urlpatterns = [
    path("manage/payments/", management_required(payments_page), name="payments"),
    path("manage/payments/add/", management_required(payment_add), name="payment_add"),
    path("manage/payments/collect/", management_required(payment_collect), name="payment_collect"),
    path("manage/payments/<int:pk>/delete/", management_required(payment_delete), name="payment_delete"),
]
