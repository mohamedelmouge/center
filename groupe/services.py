from django.db.models import Count
from django.db.models import Min

from attendance.models.attendance import Attendance
from center.models.reference import Reference
from groupe.models.group import Group
from groupe.models.schedule import Schedule
from student.models.enrollment import Enrollment
from student.models.student import Student
from api.models.session import Session
from center.services.dates import js_weekday
from center.services.dates import today
from center.services.school import SchoolMismatch
from center.services.school import school_match

def enrolled_students(group):
    """The active students enrolled in this group, by name."""
    return (
        Student.objects.filter(enrollments__group=group, enrollments__active=True, active=True)
        .select_related("group__subject")
        .prefetch_related("enrollments__group__subject")
        .distinct()
        .order_by("name")
    )


def students_in_group(group):
    """The group's roster: the students enrolled in it.

    A student with no enrollment rows at all is a row written before subjects
    existed; his main group is what he has, and he stays on that group's screen
    and gets its card.
    """
    ids = list(
        Enrollment.objects.filter(group=group, active=True, student__active=True).values_list(
            "student_id", flat=True
        )
    )
    rows = Student.objects.filter(pk__in=ids).select_related("group__subject").prefetch_related("enrollments__group__subject")
    legacy = Student.objects.filter(group=group, active=True, enrollments__isnull=True)
    return (rows | legacy).distinct().order_by("name")


def enrolled_count(group):
    return students_in_group(group).count()


def is_enrolled(student, group):
    """Whether this student sits in this group.

    A student with no enrollment rows at all is a row written by a client built
    before subjects existed: his main group is what he has, and a card for it
    still works.
    """
    if group is None:
        return False
    rows = Enrollment.objects.filter(student=student, active=True)
    if rows.exists():
        return rows.filter(group=group).exists()
    return student.group_id == group.pk


def sync_enrollments(student, groups, main=None):
    """Make the student's enrollments match this list of subjects exactly.

    A subject he leaves is switched off rather than deleted, so the months he
    paid for it and the lessons he attended there stay readable.
    """
    wanted = {group.pk: group for group in groups}
    if main is not None and main.pk not in wanted:
        wanted[main.pk] = main
    current = {row.group_id: row for row in student.enrollments.all()}
    for pk, group in wanted.items():
        row = current.get(pk)
        if row is None:
            Enrollment.objects.create(student=student, group=group, active=True)
        elif not row.active:
            row.active = True
            row.save(update_fields=["active"])
    for pk, row in current.items():
        if pk not in wanted and row.active:
            row.active = False
            row.save(update_fields=["active"])


def add_to_group(student, group):
    """Put a student in a class from the class's own screen.

    Adding is one row: the enrollment that says he sits in this subject. If he
    has no main subject yet, this one becomes it, because every card and every
    plain code reads through it. Returns (enrollment, created).
    """
    ok, message = school_match(student, group)
    if not ok:
        raise SchoolMismatch(message, "school_mismatch")
    row = Enrollment.objects.filter(student=student, group=group).first()
    created = row is None
    if created:
        row = Enrollment.objects.create(student=student, group=group, active=True)
    elif not row.active:
        row.active = True
        row.save(update_fields=["active"])
    if not student.group_id:
        student.group = group
        student.save(update_fields=["group"])
    return row, created


def groups_today(day=None):
    day = today() if day is None else day
    index = str(js_weekday(day))
    return (
        Group.objects.filter(schedule__weekday__kind=Reference.KIND_WEEKDAY, schedule__weekday__key=index)
        .annotate(lesson_time=Min("schedule__time"))
        .distinct()
        .select_related("teacher", "stage")
        .order_by("lesson_time", "name")
    )


def group_overview(day=None):
    """The classes screen in one pass: size, today's attendance and lessons.

    One query per question for the whole screen instead of a handful per card.
    """
    day = today() if day is None else day
    groups = list(
        Group.objects.select_related("subject", "stage", "teacher").order_by("subject__name", "code")
    )
    sizes = {
        row["group_id"]: row["total"]
        for row in Enrollment.objects.filter(active=True, group__in=groups)
        .values("group_id")
        .annotate(total=Count("id"))
    }
    present = {
        row["group_id"]: row["total"]
        for row in Attendance.objects.filter(group__in=groups, date=day)
        .values("group_id")
        .annotate(total=Count("id"))
    }
    lessons = {}
    for row in (
        Schedule.objects.filter(group__in=groups)
        .select_related("weekday")
        .order_by("weekday__sort", "time")
    ):
        lessons.setdefault(row.group_id, []).append(row)
    rows = []
    for group in groups:
        total = sizes.get(group.pk, 0)
        here = present.get(group.pk, 0)
        group_lessons = lessons.get(group.pk, [])
        times = [row.time for row in group_lessons if row.time]
        rows.append(
            {
                "group": group,
                "stats": {"total": total, "present": here, "absent": max(0, total - here)},
                "students": total,
                "days": "، ".join(row.weekday.label for row in group_lessons),
                "time": min(times) if times else None,
            }
        )
    return rows


def group_stats(group, day=None):
    day = today() if day is None else day
    total = enrolled_count(group)
    present = Attendance.objects.filter(group=group, date=day).count()
    return {"total": total, "present": present, "absent": max(0, total - present)}


def attendance_map(group, day):
    return {row.student_id: row for row in Attendance.objects.filter(group=group, date=day)}


def session_for(group, day, slot=1):
    """The lesson of this group on this day, created the first time it is needed."""
    session, _created = Session.objects.get_or_create(group=group, date=day, slot=slot)
    return session
