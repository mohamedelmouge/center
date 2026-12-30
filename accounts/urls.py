from django.urls import path

from accounts import selfservice

urlpatterns = [
    path("signup/", selfservice.signup_view, name="self_signup"),
    path("account/", selfservice.account_home, name="self_account"),
    path("account/link/", selfservice.account_link, name="self_link"),
    path("account/password/", selfservice.account_change_password, name="self_password"),
    path("account/reset/", selfservice.account_reset, name="self_reset"),
    path("account/new-code/", selfservice.account_new_code, name="self_new_code"),
]
