"""The manager writes an announcement, chooses who it is for, and sees who read it."""
from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_POST

from announcement import services as announcement_services
from announcement.models import AUDIENCE_CHOICES
from announcement.models import AUDIENCE_CENTER
from announcement.models import AUDIENCE_GROUP
from announcement.models import AUDIENCE_NUMBERS
from announcement.models import AUDIENCE_PARENTS
from announcement.models import AUDIENCE_STUDENT
from announcement.models import Announcement
from center.access.guards import management_required
from groupe.models.group import Group
from student.models.student import Student


def _form_context():
    return {
        "audiences": AUDIENCE_CHOICES,
        "groups": Group.objects.order_by("subject__name"),
        "students": Student.objects.filter(active=True).order_by("name")[:500],
    }


@management_required
def announcements_page(request):
    rows = Announcement.objects.select_related("group", "student").order_by("-created_at")[:200]
    context = {"rows": rows}
    context.update(_form_context())
    return render(request, "manager/announcements/announcements.html", context)


@require_POST
@management_required
def announcement_save(request):
    """Create or edit. An empty id creates a new one."""
    pk = request.POST.get("id") or ""
    row = get_object_or_404(Announcement, pk=pk) if pk else Announcement()
    row.title = (request.POST.get("title") or "").strip()
    row.body = (request.POST.get("body") or "").strip()
    # the page sends the word for the audience; the row stores the number
    row.audience = AUDIENCE_NUMBERS.get(
        (request.POST.get("audience") or "center").strip(), AUDIENCE_CENTER
    )
    group_id = request.POST.get("group") or None
    student_id = request.POST.get("student") or None
    row.group_id = group_id if row.audience in (AUDIENCE_GROUP, AUDIENCE_PARENTS) else None
    row.student_id = student_id if row.audience == AUDIENCE_STUDENT else None
    when = (request.POST.get("publish_at") or "").strip()
    row.publish_at = parse_datetime(when) if when else None
    if not row.title:
        messages.error(request, "اكتب عنوان الإعلان.")
        return redirect("announcements")
    row.created_by = row.created_by or request.user
    row.save()
    if request.POST.get("publish") == "1":
        if row.publish_at and row.publish_at > timezone.now():
            announcement_services.publish(row)
            messages.success(request, "الإعلان هينشر في الميعاد المحدد.")
        else:
            announcement_services.publish(row)
            messages.success(request, "تم نشر الإعلان.")
    else:
        messages.success(request, "تم حفظ الإعلان كمسودة.")
    return redirect("announcements")


@require_POST
@management_required
def announcement_stop(request):
    row = get_object_or_404(Announcement, pk=request.POST.get("id"))
    announcement_services.stop(row)
    messages.success(request, "تم إيقاف الإعلان.")
    return redirect("announcements")


@management_required
def announcement_readers(request, pk):
    row = get_object_or_404(Announcement, pk=pk)
    return render(
        request,
        "manager/announcements/readers.html",
        {"row": row, "readers": announcement_services.readers(row), "count": announcement_services.reader_count(row)},
    )
