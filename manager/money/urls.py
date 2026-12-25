from django.urls import path

from center.access.guards import management_required
from manager.money.views import (
    category_delete,
    category_save,
    expense_add,
    expense_delete,
    money_page,
    revenue_add,
    revenue_delete,
)


urlpatterns = [
    path("manage/money/", management_required(money_page), name="money"),
    path("manage/money/category/", management_required(category_save), name="category_save"),
    path("manage/money/category/<int:pk>/delete/", management_required(category_delete), name="category_delete"),
    path("manage/money/expense/", management_required(expense_add), name="expense_add"),
    path("manage/money/revenue/", management_required(revenue_add), name="revenue_add"),
    path("manage/money/expense/<int:pk>/delete/", management_required(expense_delete), name="expense_delete"),
    path("manage/money/revenue/<int:pk>/delete/", management_required(revenue_delete), name="revenue_delete"),
]
