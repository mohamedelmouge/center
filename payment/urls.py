urlpatterns=[
    path("manage/payments/", management_required(views.payments_page), name="payments"),
    path("manage/payments/add/", management_required(views.payment_add), name="payment_add"),
    path("manage/payments/collect/", management_required(views.payment_collect), name="payment_collect"),
    path(
        "manage/payments/<int:pk>/delete/",
        management_required(views.payment_delete),
        name="payment_delete",
    ),
]