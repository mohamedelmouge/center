from django.urls import path

from center.access.guards import management_required
from manager.devices import views


urlpatterns = [
    path("manage/devices/", management_required(views.devices_page), name="devices"),
    path("manage/devices/approve/", views.device_approve, name="device_approve"),
    path("manage/devices/revoke/", views.device_revoke, name="device_revoke"),
    path("manage/devices/<int:device_id>/target/", management_required(views.device_target), name="device_target"),
]
