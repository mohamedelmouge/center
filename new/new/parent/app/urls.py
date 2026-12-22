from django.urls import path

from . import announcements as announcements_views
from . import auth
from . import children
from . import comments
from . import sync

urlpatterns = [
    path("api/parent/ping/", auth.ping, name="api_parent_ping"),
    path("api/parent/login/", auth.login, name="api_parent_login"),
    path("api/parent/logout/", auth.logout, name="api_parent_logout"),
    path("api/parent/children/", children.children, name="api_parent_children"),
    path("api/parent/home/", children.home, name="api_parent_home"),
    path("api/parent/attendance/", children.attendance, name="api_parent_attendance"),
    path("api/parent/payments/", children.payments, name="api_parent_payments"),
    path("api/parent/grades/", children.grades, name="api_parent_grades"),
    path("api/parent/notices/", children.notices, name="api_parent_notices"),
    path("api/parent/comments/", comments.list_comments, name="api_parent_comments"),
    path("api/parent/comments/add/", comments.add_comment, name="api_parent_comment_add"),
    path("api/parent/sync/", sync.sync_snapshot, name="api_parent_sync"),
    path("api/parent/announcements/", announcements_views.announcements, name="api_parent_announcements"),
    path("api/parent/announcements/read/", announcements_views.announcement_read, name="api_parent_announcement_read"),
    path("api/parent/videos/", children.videos, name="api_parent_videos"),
]
