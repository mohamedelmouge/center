from django.urls import path

from center.access.guards import management_required
from manager.dashboard.views import dashboard


urlpatterns = [
    path("manage/", management_required(dashboard), name="dashboard"),
]
