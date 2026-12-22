from django.urls import path

from center.access.guards import management_required
from manager.devices.views import device_target


urlpatterns = [
    path("manage/devices/<int:device_id>/target/", management_required(device_target), name="device_target"),
]
