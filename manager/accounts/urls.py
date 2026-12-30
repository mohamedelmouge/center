from django.urls import path

from center.access.guards import management_required
from manager.accounts.views import (
    account_create,
    account_delete,
    account_password,
    account_toggle,
    accounts_page,
    assistant_create,
    assistant_toggle,
    login_log,
    logout_everywhere,
    account_reset,
    my_password,
    request_approve,
    request_reject,
)


urlpatterns = [
    path("manage/accounts/", management_required(accounts_page), name="accounts"),
    path("manage/requests/<int:pk>/approve/", request_approve, name="request_approve"),
    path("manage/requests/<int:pk>/reject/", request_reject, name="request_reject"),
    path("manage/accounts/assistant/", management_required(assistant_create), name="assistant_create"),
    path("manage/accounts/assistant/toggle/", management_required(assistant_toggle), name="assistant_toggle"),
    path("manage/accounts/create/", management_required(account_create), name="account_create"),
    path("manage/accounts/password/", management_required(account_password), name="account_password"),
    path("manage/accounts/toggle/", management_required(account_toggle), name="account_toggle"),
    path("manage/accounts/delete/", management_required(account_delete), name="account_delete"),
    path("manage/accounts/log/", management_required(login_log), name="login_log"),
    path("manage/accounts/reset/", management_required(account_reset), name="account_reset"),
    path("manage/accounts/my-password/", management_required(my_password), name="my_password"),
    path("manage/accounts/logout-all/", management_required(logout_everywhere), name="logout_everywhere"),
]
