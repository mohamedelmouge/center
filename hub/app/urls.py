from django.urls import path

from hub.app import centers

urlpatterns = [
    path("api/centers/login/", centers.login, name="api_centers_login"),
    path("api/centers/logout/", centers.logout, name="api_centers_logout"),
    path("api/centers/", centers.centers, name="api_centers"),
    path("api/centers/requests/", centers.my_requests, name="api_centers_requests"),
    path("api/centers/<slug:slug>/request/", centers.ask, name="api_centers_ask"),
]
