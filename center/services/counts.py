from attendance.models.attendance import Attendance
from exam.models.exam import Exam
from groupe.models.group import Group
from payment.models.payment import Payment
from teacher.models import Teacher
from student.models.student import Student
from center.services.cache import remember
from center.services.dates import month_key
from center.services.dates import today
from center.services.format import format_money

def recent_activity(limit=6):
    rows = []
    for payment in Payment.objects.select_related("student").order_by("-date", "-id")[:limit]:
        rows.append(
            {
                "date": payment.date,
                "text": f"تحصيل {format_money(payment.amount)} — {payment.student.name}",
                "kind": "payment",
            }
        )
    for record in Attendance.objects.select_related("student").order_by("-date", "-time", "-id")[:limit]:
        rows.append(
            {
                "date": record.date,
                "text": f"حضور {record.student.name}",
                "kind": "attendance",
            }
        )
    rows.sort(key=lambda row: row["date"], reverse=True)
    return rows[:limit]


def dashboard_counts(key=None, day=None):
    """The numbers the dashboard shows: read once, kept until something changes.

    They change when someone adds a student or marks attendance, and every such
    write drops what was kept, so the dashboard never shows a stale number and
    never counts the whole center on every render.
    """
    from payment.services import unpaid_count

    key = month_key(key)
    day = today() if day is None else day

    def build():
        return {
            "students": Student.objects.filter(active=True).count(),
            "groups": Group.objects.count(),
            "present_today": Attendance.objects.filter(date=day).count(),
            "unpaid": unpaid_count(key),
        }

    return remember(f"dashboard-counts:{key}:{day}", build)


def counts():
    return {
        "students": Student.objects.count(),
        "groups": Group.objects.count(),
        "attendance": Attendance.objects.count(),
        "payments": Payment.objects.count(),
        "exams": Exam.objects.count(),
        "teachers": Teacher.objects.count(),
    }
