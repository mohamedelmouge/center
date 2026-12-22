from django.urls import path

from center.auth.views import login_view, logout_view, setup_view


urlpatterns = [
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    path("setup/", setup_view, name="setup"),
]
