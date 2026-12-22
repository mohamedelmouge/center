from django.views.decorators.http import require_safe

from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from center import services
from student.app.auth import api_student
from student.app.payload import _attendance_rows
from student.app.payload import _month_summary
from student.app.payload import _months_with_labels
from student.app.payload import _student_payload

@require_safe
@api_student
def attendance(request):
    student = request.api_student
    return _json(
        {
            "center": _center_payload(),
            "student": _student_payload(student),
            "month": _month_summary(student),
            "months": _months_with_labels(services.student_attendance_by_month(student)),
            "records": _attendance_rows(student, 200),
        }
    )
