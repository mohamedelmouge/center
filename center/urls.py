from django.urls import path
from . import views,accounts


urlpatterns = [
    # ------------------------------------------------------------------
    # entry, sign in, first run
    # ------------------------------------------------------------------
    path("", views.home, name="home"),
    path("api/student-app/latest/", views.student_app_latest, name="student_app_latest"),
    path("app/student-app.apk", views.student_app_download, name="student_app_download"),
    path("api/app/latest/", views.app_latest, name="app_latest"),
    path("app/manager-app.apk", views.app_download, name="app_download"),
    path("login/", accounts.login_view, name="login"),
    path("logout/", accounts.logout_view, name="logout"),
    path("setup/", accounts.setup_view, name="setup"),

]
