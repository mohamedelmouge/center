from django.urls import include, path

from center.views import home


urlpatterns = [
    path("", home, name="home"),
    path("", include("center.auth.urls")),
]
