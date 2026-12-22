"""The center's side of the parent threads: read them, reply, mark them read."""
from django.contrib import messages
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center.access.guards import management_required
from comments import services as comment_services
from comments.models import ROLE_CENTER
from student.models.student import Student


@management_required
def comments_page(request):
    student_id = request.GET.get("student")
    student = Student.objects.filter(pk=student_id).first() if student_id else None
    rows = []
    if student is not None:
        rows = comment_services.threads_for_student(student)
        comment_services.mark_read_by_center(student)
    return render(
        request,
        "manager/comments/comments.html",
        {
            "students": Student.objects.filter(active=True).order_by("name")[:500],
            "student": student,
            "rows": rows,
        },
    )


@require_POST
@management_required
def comment_reply(request):
    student = Student.objects.filter(pk=request.POST.get("student")).first()
    if student is None:
        messages.error(request, "اختار طالب.")
        return redirect("comments")
    entity = request.POST.get("entity") or "notice"
    entity_id = request.POST.get("entity_id") or 0
    row, state = comment_services.add(
        request.user, student, entity, entity_id, request.POST.get("body"), role=ROLE_CENTER
    )
    if row is None:
        messages.error(request, "اكتب الرد.")
    else:
        messages.success(request, "تم إرسال الرد.")
    return redirect(f"/manage/comments/?student={student.pk}")
