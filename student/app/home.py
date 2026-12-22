from datetime import timedelta

from django.views.decorators.http import require_safe

from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from api.tokens import date_payload as _date_payload
from center import services
from attendance.models.attendance import Attendance
from student.app.auth import api_student
from student.app.payload import _attendance_rows
from student.app.payload import _grade_rows
from student.app.payload import _month_summary
from student.app.payload import _payment_rows
from student.app.payload import _student_payload
from student.app.payload import _video_payload
from video import grants as video_grants
from video import services as video_services

def _video_row_for(student, video):
    row = video_services.video_row(video)
    grant = video_grants.make_grant(row["id"], student.user_id)
    row["play"] = f"/play/{row['id']}/{grant}/"
    row["thumb"] = f"/thumb/{row['id']}/{grant}/" if row["youtube_id"] else ""
    return row


@require_safe
@api_student
def home(request):
    student = request.api_student
    group = student.group
    next_session = None
    if group is not None:
        start = services.today()
        if Attendance.objects.filter(student=student, group=group, date=start).exists():
            start = start + timedelta(days=1)
        next_session = services.next_session_date(group, start)
    return _json(
        {
            "center": _center_payload(),
            "student": _student_payload(student),
            "month": _month_summary(student),
            "next_session": _date_payload(next_session),
            "average": services.student_average(student),
            "grades": _grade_rows(student, 4),
            "attendance": _attendance_rows(student, 5),
            "payments": _payment_rows(student, 5),
            # the newest videos, so a new one is the first thing he sees
            "videos": [
                _video_payload(_video_row_for(student, video))
                for video, _archived in video_services.library_for(student)[:3]
            ],
            "videos_count": len(video_services.library_for(student)),
        }
    )
