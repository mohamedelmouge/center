"""What a parent may read about a child — the same numbers the student sees.

Every figure comes from the student app's own payload builders, so the parent
screen and the student screen cannot drift apart.
"""
from student.app.payload import _attendance_rows
from student.app.payload import _grade_rows
from student.app.payload import _month_summary
from student.app.payload import _payment_rows
from student.app.payload import _student_payload
from student.models.student import Student
from center import services
from center.models.notice import Notice


def children_of(user):
    """The students this parent is linked to, in the center's order."""
    if not user or not user.is_authenticated:
        return Student.objects.none()
    profile = getattr(user, "parent_profile", None)
    if profile is None:
        return Student.objects.none()
    return Student.objects.filter(parent_links__parent=profile).select_related("group", "group__teacher").distinct()


def child_for(user, child_id):
    """One child of this parent, or None when the id is not theirs."""
    try:
        child_id = int(child_id)
    except (TypeError, ValueError):
        return None
    return children_of(user).filter(pk=child_id).first()


def default_child(user):
    return children_of(user).first()


def child_rows(user):
    """The children as the switcher needs them: id, name, code, group."""
    return [
        {
            "id": student.pk,
            "name": student.name,
            "code": student.code,
            "group": student.group.name if student.group else "",
        }
        for student in children_of(user)
    ]


def child_home(student, key=None):
    """Everything the parent's home screen shows for one child."""
    key = key or services.month_key()
    return {
        "student": _student_payload(student),
        "month": _month_summary(student, key),
        "attendance": _attendance_rows(student, limit=5),
        "grades": _grade_rows(student, limit=4),
        "payments": _payment_rows(student, limit=5),
        "notices": notice_rows(student),
    }


def notice_rows(student=None, limit=10):
    """The center's own notices, newest first — the same list the apps show."""
    rows = Notice.objects.order_by("-seq")[:limit]
    return [
        {
            "id": row.pk,
            "title": row.title,
            "body": row.body,
            "kind": row.kind,
            "created_at": row.created_at.isoformat() if row.created_at else "",
        }
        for row in rows
    ]


def attendance_of(student, limit=None):
    return _attendance_rows(student, limit=limit)


def payments_of(student, limit=None):
    return _payment_rows(student, limit=limit)


def grades_of(student, limit=None):
    return _grade_rows(student, limit=limit)


def link(parent_profile, student, relation=""):
    from .models import ParentLink

    link_row, _created = ParentLink.objects.get_or_create(
        parent=parent_profile, student=student, defaults={"relation": relation}
    )
    return link_row


def unlink(parent_profile, student):
    from .models import ParentLink

    return ParentLink.objects.filter(parent=parent_profile, student=student).delete()


def find_student(text):
    """A student by code or by phone, so the manager can link without the id."""
    text = (text or "").strip()
    if not text:
        return None
    student = Student.objects.filter(code=text).first()
    if student is not None:
        return student
    return Student.objects.filter(phone=text).first() if hasattr(Student, "phone") else None


def parent_for_phone(phone):
    """The parent account already using this phone, if any."""
    from .models import ParentProfile

    return ParentProfile.objects.filter(phone=phone).select_related("user").first()
