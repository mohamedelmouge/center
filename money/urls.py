urlpatterns=[
    path("manage/money/", management_required(views.money_page), name="money"),
    path("manage/money/expense/", management_required(views.expense_add), name="expense_add"),
    path("manage/money/revenue/", management_required(views.revenue_add), name="revenue_add"),
    path(
        "manage/money/expense/<int:pk>/delete/",
        management_required(views.expense_delete),
        name="expense_delete",
    ),
    path(
        "manage/money/revenue/<int:pk>/delete/",
        management_required(views.revenue_delete),
        name="revenue_delete",
    ),
]