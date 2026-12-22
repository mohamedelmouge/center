from django.urls import path

from center.access.guards import management_required
from manager.assistants.views import assistant_notice, assistant_shift_start, assistants_page


urlpatterns = [
    path("manage/assistants/", management_required(assistants_page), name="assistants"),
    path("manage/assistants/shift/", management_required(assistant_shift_start), name="assistant_shift_start"),
    path("manage/assistants/notice/", management_required(assistant_notice), name="assistant_notice"),
]
