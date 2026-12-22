from django.urls import path

from center.access.guards import management_required
from manager.reports.views import reports_page


urlpatterns = [
    path("manage/reports/", management_required(reports_page), name="reports"),
]
