from django.views.decorators.http import require_safe

from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from barcode.qr.render import qr_svg
from student.app.auth import api_student
from student.app.payload import _student_payload

@require_safe
@api_student
def card(request):
    student = request.api_student
    rows = [
        row
        for row in student.enrollments.all()
        if row.active and row.group_id
    ]
    return _json(
        {
            "center": _center_payload(),
            "student": _student_payload(student),
            "svg": qr_svg(student.code),
            # the same card, one barcode per subject: the scanner marks the
            # subject the barcode names instead of guessing from the student.
            "barcodes": [
                {
                    "label": row.group.name,
                    "code": f"{student.code}#{row.group.code}",
                    "svg": qr_svg(f"{student.code}#{row.group.code}"),
                }
                for row in rows
            ],
        }
    )
