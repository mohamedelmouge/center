"""The rows a list of students is built from.

Every student list - the manager's screen and the app's - shows the same few
things: his code, his name, his phone, his subjects and their prices. Reading
whole student objects, with every column and a query per subject, is what made
that list the slowest screen; one lean query plus one prefetch is enough.
"""

from django.db.models import Prefetch

from student.models.enrollment import Enrollment
from student.models.student import Student

STUDENT_COLUMNS = (
    "id",
    "code",
    "name",
    "phone",
    "school_stage",
    "school_grade",
    "group_id",
    "active",
    "paid_through",
    "group__subject__name",
    "group__sessions_per_month",
    "group__monthly_fee",
    "group__stage__name",
    "group__teacher__name",
)

ENROLLMENT_COLUMNS = (
    "id",
    "student_id",
    "group_id",
    "active",
    "group__subject__name",
    "group__code",
    "group__monthly_fee",
    "group__sessions_per_month",
)


def list_queryset():
    """Students with only the columns a row shows, and their subjects in one query."""
    return Student.objects.select_related(
        "group__subject", "group__stage", "group__teacher"
    ).only(*STUDENT_COLUMNS).prefetch_related(
        Prefetch(
            "enrollments",
            queryset=Enrollment.objects.select_related("group__subject").only(
                *ENROLLMENT_COLUMNS
            ),
        )
    )
