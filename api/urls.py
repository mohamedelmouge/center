"""URLs of api: device registration and status."""
from django.urls import include, path

from . import register as register_views

urlpatterns = [
    path("api/device/register/", register_views.register, name="api_device_register"),
    path("api/device/status/", register_views.status, name="api_device_status"),
]
