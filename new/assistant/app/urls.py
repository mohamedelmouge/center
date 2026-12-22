from django.urls import path

from assistant.app.notices import notices, notices_read
from assistant.app.roster import assistant_detail, assistants
from assistant.app.shifts import assistant_checkin, assistant_checkout, assistant_me


urlpatterns = [
    path("api/manage/assistant/me/", assistant_me, name="api_manage_assistant_me"),
    path("api/manage/assistant/checkin/", assistant_checkin, name="api_manage_assistant_checkin"),
    path("api/manage/assistant/checkout/", assistant_checkout, name="api_manage_assistant_checkout"),
    path("api/manage/assistants/", assistants, name="api_manage_assistants"),
    path("api/manage/assistants/<int:pk>/", assistant_detail, name="api_manage_assistant"),
    path("api/manage/notices/", notices, name="api_manage_notices"),
    path("api/manage/notices/read/", notices_read, name="api_manage_notices_read"),
]
