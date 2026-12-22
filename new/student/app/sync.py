from django.utils import timezone
from django.views.decorators.http import require_safe

from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from student.app.auth import api_student
from student.app.payload import _attendance_rows
from student.app.payload import _grade_rows
from student.app.payload import _month_summary
from student.app.payload import _payment_rows
from student.app.payload import _student_payload

@require_safe
@api_student
def sync_snapshot(request):
    """What the student app keeps on the phone: his own record, nothing else.

    There is no student id in the URL and no way to ask for another student: every
    row here is filtered by the Student behind the caller's token.
    """
    student = request.api_student
    return _json(
        {
            "server_time": timezone.now().isoformat(),
            "center": _center_payload(),
            "student": _student_payload(student),
            "month": _month_summary(student),
            "groups": [
                {"code": row.group.code, "name": row.group.name}
                for row in student.enrollments.filter(active=True).select_related("group")
            ],
            "attendance": _attendance_rows(student, 120),
            "grades": _grade_rows(student, 60),
            "payments": _payment_rows(student, 60),
        }
    )
