from django.views.decorators.http import require_safe

from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from center import services
from student.app.auth import api_student
from student.app.payload import _video_payload

@require_safe
@api_student
def videos(request):
    """The videos the center shares, newest first. Read-only for the student."""
    rows = [services.video_row(video) for video in services.student_videos()]
    return _json(
        {
            "center": _center_payload(),
            "count": len(rows),
            "videos": [_video_payload(row) for row in rows],
        }
    )
