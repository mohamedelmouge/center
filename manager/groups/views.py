from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center import services
from center.access.guards import guarded
from center.models.stage import Stage
from groupe.models.group import Group
from student.models.student import Student
from center.views import _form_errors
from groupe.forms import GroupForm
from groupe.forms import ScheduleFormSet
from groupe.forms import clean_schedule_formset

@require_POST
@guarded
def group_enroll(request, pk):
    """Add a student to this class from the class's own page."""
    group = get_object_or_404(Group, pk=pk)
    student = get_object_or_404(Student, pk=request.POST.get("student_id") or 0)
    ok, warning = services.school_match(student, group)
    if not ok:
        messages.error(request, warning)
        return redirect("group_sheet", pk=group.pk)
    _row, created = services.add_to_group(student, group)
    if created:
        messages.success(request, f"تم ضم {student.name} لمجموعة {group.name}")
    else:
        messages.info(request, f"{student.name} في {group.name} بالفعل")
    if warning:
        messages.warning(request, warning)
    return redirect("group_sheet", pk=group.pk)


def groups_page(request):
    day = services.today()
    rows = []
    for group in Group.objects.select_related("teacher__subject", "subject", "stage").prefetch_related("schedule__weekday"):
        rows.append(
            {
                "group": group,
                "stats": services.group_stats(group, day),
                "days": "، ".join(group.weekday_labels()),
                "students": services.enrolled_count(group),
            }
        )
    return render(request, "manager/groups/groups.html", {"rows": rows})


def group_form(request, pk=None):
    """The group's own settings, including its weekly lessons.

    The lessons are the formset: he fills one row per lesson, and that is the
    number of lessons a week the group has.
    """
    group = get_object_or_404(Group, pk=pk) if pk else None
    if request.method == "POST":
        form = GroupForm(request.POST, instance=group)
        formset = ScheduleFormSet(request.POST, instance=form.instance)
        form_ok = form.is_valid()
        formset_ok = formset.is_valid()
        # always checked: the duplicate-day refusal is ours, not the formset's
        schedule_errors = clean_schedule_formset(formset)
        if form_ok and formset_ok and not schedule_errors:
            saved = form.save()
            formset.instance = saved
            formset.save()
            messages.success(request, f"تم {'تعديل' if group else 'إنشاء'} المجموعة {saved.name}")
            return redirect("groups")
        for message in schedule_errors:
            messages.error(request, message)
        if not form_ok:
            messages.error(request, _form_errors(form))
        if not formset_ok:
            messages.error(request, "راجع أيام ومواعيد الحصص تحت.")
    else:
        form = GroupForm(instance=group)
        formset = ScheduleFormSet(instance=group) if group else ScheduleFormSet()
    return render(
        request,
        "manager/groups/group_form.html",
        {"form": form, "formset": formset, "group": group, "stages": Stage.objects.all()},
    )


@require_POST
@guarded
def group_delete(request, pk):
    group = get_object_or_404(Group, pk=pk)
    name = group.name
    group.delete()
    messages.success(request, f"تم حذف المجموعة {name}")
    return redirect("groups")
