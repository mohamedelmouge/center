from center.models.attendance import Attendance
from center.models.exams import Exam
from center.models.groups import Group
from center.models.money import Payment
from center.models.people import Teacher
from center.models.students import Student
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


def counts():
    return {
        "students": Student.objects.count(),
        "groups": Group.objects.count(),
        "attendance": Attendance.objects.count(),
        "payments": Payment.objects.count(),
        "exams": Exam.objects.count(),
        "teachers": Teacher.objects.count(),
    }
