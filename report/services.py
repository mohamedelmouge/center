from django.utils import timezone

from attendance.models.attendance import Attendance
from groupe.models.group import Group
from student.models.enrollment import Enrollment
from student.models.student import Student
from center.services.dates import js_weekday
from center.services.dates import month_bounds
from center.services.dates import month_key
from center.services.dates import today
from center.services.format import ZERO
from groupe.services import enrolled_count

def teacher_sessions(teacher, key=None):
    """One session per (group, date) that has attendance recorded for this teacher."""
    first, last = month_bounds(key)
    rows = (
        Attendance.objects.filter(
            group__teacher=teacher, date__gte=first, date__lte=last
        )
        .values("group_id", "date")
        .order_by()
        .distinct()
    )
    return len(list(rows))


def teacher_due(teacher, key=None):
    return (teacher.session_pay or ZERO) * teacher_sessions(teacher, key)


def attendance_rate(key=None):
    first, last = month_bounds(key)
    records = Attendance.objects.filter(date__gte=first, date__lte=last)
    days = sorted({row.date for row in records})
    if not days:
        return 0
    possible = 0
    for day in days:
        index = str(js_weekday(day))
        for group in Group.objects.filter(schedule__weekday__key=index).distinct():
            possible += enrolled_count(group)
    if not possible:
        return 0
    # a makeup can put more heads in a session than the group has students,
    # so the ratio can pass 100: a percentage over 100 is not a thing to show.
    return min(100, round(records.count() / possible * 100))


def group_report(key=None):
    first, last = month_bounds(key)
    rows = []
    for group in Group.objects.select_related("teacher").all():
        records = Attendance.objects.filter(group=group, date__gte=first, date__lte=last)
        days = records.order_by().values("date").distinct().count()
        total = enrolled_count(group)
        present = records.count()
        possible = days * total
        rows.append(
            {
                "group": group,
                "days": days,
                "present": present,
                "absent": max(0, possible - present),
                "rate": min(100, round(present / possible * 100)) if possible else 0,
            }
        )
    return rows


def absent_ranking(key=None, limit=5):
    """The students with the most missed lessons, summed over their subjects."""
    first, last = month_bounds(key)
    buckets = {}
    enrollments = (
        Enrollment.objects.filter(active=True, student__active=True)
        .select_related("student", "group")
        .order_by("student__name")
    )
    for enrollment in enrollments:
        student = enrollment.student
        group_records = Attendance.objects.filter(
            group=enrollment.group, date__gte=first, date__lte=last
        )
        days = group_records.order_by().values("date").distinct().count()
        present = group_records.filter(student=student).count()
        absent = max(0, days - present)
        if not absent:
            continue
        bucket = buckets.setdefault(student.pk, {"student": student, "absent": 0, "groups": []})
        bucket["absent"] += absent
        bucket["groups"].append(enrollment.group.name)
    rows = list(buckets.values())
    rows.sort(key=lambda row: row["absent"], reverse=True)
    return rows[:limit]


def student_attendance_by_month(student, limit=12):
    buckets = {}
    for record in Attendance.objects.filter(student=student).order_by("-date", "-time", "-id"):
        key = record.date.strftime("%Y-%m")
        bucket = buckets.setdefault(key, {"key": key, "count": 0, "makeup": 0})
        bucket["count"] += 1
        if record.status == Attendance.STATUS_MAKEUP:
            bucket["makeup"] += 1
    return list(buckets.values())[:limit]


def manager_snapshot(day=None):
    """Everything a management phone needs to keep working with no server.

    Deliberately lean: codes and names to resolve a scan on the device, and this
    month's attendance so the roster and the duplicate check work offline.
    """
    day = today() if day is None else day
    first, last = month_bounds(month_key(day))
    from center.models.center import Center as _Center

    server_base = _Center.get().api_base

    groups = []
    for group in Group.objects.select_related("teacher", "subject").prefetch_related("schedule__weekday").order_by("subject__name"):
        groups.append(
            {
                "code": group.code,
                "name": group.name,
                "subject": (group.teacher.subject.name if group.teacher and group.teacher.subject_id else "") or "",
                "teacher": (group.teacher.name if group.teacher else "") or "",
                "time": group.time.strftime("%H:%M") if group.time else "",
                "weekdays": group.weekday_labels(),
            }
        )

    students = []
    for student in Student.objects.prefetch_related("enrollments__group").order_by("name"):
        codes = [row.group.code for row in student.enrollments.all() if row.active]
        if not codes and student.group_id:
            codes = [student.group.code]
        students.append(
            {
                "code": student.code,
                "name": student.name,
                "active": student.active,
                "groups": codes,
            }
        )

    from center.models.center import Center

    attendance = [
        {
            "student": row.student.code,
            "group": row.group.code if row.group_id else "",
            "date": row.date.isoformat(),
            "slot": row.session.slot if row.session_id else 1,
            "status": row.status,
        }
        for row in Attendance.objects.filter(date__gte=first, date__lte=last)
        .select_related("student", "group", "session")
        .order_by("date")
    ]

    return {
        "server_base": server_base,
        "server_time": timezone.now().isoformat(),
        "today": day.isoformat(),
        "month": month_key(day),
        "center": {"name": Center.get().name, "currency": Center.get().currency},
        "groups": groups,
        "students": students,
        "attendance": attendance,
    }
