from django.shortcuts import render
from django.views.decorators.http import require_safe

from barcode.qr.render import qr_svg
from center.access.guards import student_required
from center.models.center import Center
from student.home.views import _me

@require_safe
@student_required
def card_page(request):
    student = _me(request)
    return render(
        request,
        "student/card/portal/card.html",
        {
            "student": student,
            "group": student.group,
            "center": Center.get(),
            "svg": qr_svg(student.code),
        },
    )
