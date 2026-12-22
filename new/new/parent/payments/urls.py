from django.urls import path

from . import views

urlpatterns = [
    path("parent/payments/", views.page, name="parent_payments"),
]
