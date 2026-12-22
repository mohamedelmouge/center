from django.db.models import Q
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from api.json import error as _error
from api.json import json_response as _json
from api.tokens import center_payload as _center_payload
from api.tokens import money_payload as _money
from center import services
from center.models.attendance import Attendance
from center.models.choices import SCHOOL_GRADES
from center.models.groups import Group
from center.models.money import Payment
from center.models.students import Student
from manager.app.base import MAX_LIST
from manager.app.base import MONTH_RE
from manager.app.base import _assistant
from manager.app.base import _body
from manager.app.base import _invalid
from manager.app.base import _parse_money
from manager.app.base import _scoped_group_ids
from manager.app.base import _student_in_scope
from manager.app.base import api_manager
from manager.app.payload import _attendance_row
from manager.app.payload import _attended_counts
from manager.app.payload import _month_payload
from manager.app.payload import _payment_row
from manager.app.payload import _student_row

class _SchoolProbe:
    """Just enough of a Student for services.school_match, before a save."""

    def __init__(self, name, stage, grade):
        self.name = name
        self.school_stage = stage
        self.school_grade = grade

    def get_school_stage_display(self):
        return dict(Student.SCHOOL_STAGE_CHOICES).get(self.school_stage, "")

    def school_label(self):
        for value, label in SCHOOL_GRADES.get(self.school_stage, []):
            if value == self.school_grade:
                return label
        return self.get_school_stage_display()


def _student_from_body(body, instance=None):
    """Validate the fields the app may set on a Student. Raises ValueError(message)."""
    name = str(body.get("name") or "").strip()
    if not name:
        raise ValueError("اكتب اسم الطالب")
    if len(name) > 120:
        raise ValueError("الاسم أطول من 120 حرف")

    code = str(body.get("code") or "").strip()
    if not code:
        code = instance.code if instance is not None else services.next_student_code()
    if len(code) > 30:
        raise ValueError("الكود أطول من 30 حرف")
    clash = Student.objects.filter(code=code)
    if instance is not None:
        clash = clash.exclude(pk=instance.pk)
    other = clash.first()
    if other is not None:
        raise ValueError(f"الكود مستخدم بالفعل للطالب {other.name}")

    group = None
    raw_group = body.get("group_id", None)
    if raw_group not in (None, "", 0, "0"):
        try:
            group_pk = int(raw_group)
        except (TypeError, ValueError):
            raise ValueError("المجموعة غير صحيحة")
        group = Group.objects.filter(pk=group_pk).first()
        if group is None:
            raise ValueError("المجموعة مش موجودة")

    group_ids = None
    if "group_ids" in body and isinstance(body.get("group_ids"), list):
        group_ids = []
        for raw in body.get("group_ids"):
            try:
                group_ids.append(int(raw))
            except (TypeError, ValueError):
                raise ValueError("المواد غير صحيحة")
        found = set(Group.objects.filter(pk__in=group_ids).values_list("pk", flat=True))
        missing = [pk for pk in group_ids if pk not in found]
        if missing:
            raise ValueError("في مادة مش موجودة")

    pay_type = str(body.get("pay_type") or (instance.pay_type if instance else Student.PAY_MONTH)).strip()
    if pay_type not in dict(Student.PAY_CHOICES):
        raise ValueError("نوع الدفع غير صحيح")

    paid_through = str(
        body.get("paid_through", instance.paid_through if instance else "") or ""
    ).strip()
    if paid_through and not MONTH_RE.match(paid_through):
        raise ValueError("الشهر المدفوع لازم يكون بالشكل 2026-12")

    raw_stage = str(body.get("school_stage", instance.school_stage if instance else "") or "").strip()
    raw_grade = str(body.get("school_grade", instance.school_grade if instance else "") or "").strip()
    if raw_stage and raw_stage not in dict(Student.SCHOOL_STAGE_CHOICES):
        raise ValueError("المرحلة الدراسية غير صحيحة")
    school_stage, school_grade = services.clean_school(raw_stage, raw_grade)
    if raw_grade and not school_grade:
        raise ValueError("السنة الدراسية دي مش مناسبة للمرحلة")
    if instance is None and not (school_stage and school_grade):
        raise ValueError("المرحلة الدراسية والسنة الدراسية مطلوبين للطالب الجديد")

    # A student only joins a class of his own stage and year. Moving him is what
    # is checked, so an old student whose class and data disagree still edits.
    if group is not None:
        old_group = instance.group_id if instance is not None else None
        if old_group != group.pk:
            ok, message = services.school_match(
                _SchoolProbe(name, school_stage, school_grade), group
            )
            if not ok:
                raise ValueError(message)

    data = {
        "name": name,
        "code": code,
        "school_stage": school_stage,
        "school_grade": school_grade,
        "group": group,
        "phone": str(body.get("phone", instance.phone if instance else "") or "").strip()[:30],
        "guardian_phone": str(
            body.get("guardian_phone", instance.guardian_phone if instance else "") or ""
        ).strip()[:30],
        "pay_type": pay_type,
        "session_price": _parse_money(
            body, "session_price", "قيمة الحصة", instance.session_price if instance else services.ZERO
        ),
        "monthly_fee": _parse_money(
            body, "monthly_fee", "اشتراك الشهر", instance.monthly_fee if instance else services.ZERO
        ),
        "paid_through": paid_through,
        "active": bool(body.get("active", instance.active if instance else True)),
    }
    if group_ids is not None:
        data["group_ids"] = group_ids
    return data


def _apply_subjects(student, group_ids):
    """Write the subjects the app sent as this student's enrollments."""
    groups = list(Group.objects.filter(pk__in=group_ids))
    services.sync_enrollments(student, groups, main=student.group)


@require_http_methods(["GET", "POST"])
@csrf_exempt
@api_manager
def students(request):
    if request.method == "POST":
        if _assistant(request) is not None:
            return _error("حساب المساعد مش بيضيف أو يعدّل طلاب.", 403, "assistant_forbidden")
        body = _body(request)
        if body is None:
            return _error("طلب غير صالح.", 400, "bad_json")
        try:
            data = _student_from_body(body)
        except ValueError as exc:
            return _invalid(str(exc))
        subjects = data.pop("group_ids", None)
        student = Student.objects.create(**data)
        if subjects is not None:
            _apply_subjects(student, subjects)
        return _json(
            {
                "ok": True,
                "message": f"تم إضافة الطالب {student.name} — الكود {student.code}",
                "student": _student_row(student),
            },
            status=201,
        )

    key = services.month_key()
    query = str(request.GET.get("q") or "").strip()
    rows = (
        Student.objects.select_related("group", "group__stage", "group__teacher")
        .prefetch_related("enrollments__group")
        .order_by("name")
    )
    scoped = _scoped_group_ids(request)
    if scoped is not None:
        rows = rows.filter(
            Q(group_id__in=scoped) | Q(enrollments__group_id__in=scoped)
        ).distinct()
    stage_filter = str(request.GET.get("school_stage") or "").strip()
    grade_filter = str(request.GET.get("school_grade") or "").strip()
    if stage_filter in dict(Student.SCHOOL_STAGE_CHOICES):
        rows = rows.filter(school_stage=stage_filter)
        if grade_filter:
            rows = rows.filter(school_grade=grade_filter)
    if query:
        rows = rows.filter(
            Q(name__icontains=query)
            | Q(code__icontains=query)
            | Q(phone__icontains=query)
            | Q(guardian_phone__icontains=query)
        )
    group_id = str(request.GET.get("group") or "").strip()
    if group_id.isdigit():
        rows = rows.filter(enrollments__group_id=int(group_id), enrollments__active=True).distinct()
    students_list = list(rows[:MAX_LIST])
    attended = _attended_counts(students_list, key)
    return _json(
        {
            "month": _month_payload(key),
            "query": query,
            "total": Student.objects.count(),
            "shown": len(students_list),
            "rows": [_student_row(s, key, attended.get(s.pk, 0)) for s in students_list],
        }
    )


@require_http_methods(["GET", "POST"])
@csrf_exempt
@api_manager
def student_detail(request, pk):
    student = (
        Student.objects.select_related("group", "group__stage", "group__teacher")
        .prefetch_related("enrollments__group")
        .filter(pk=pk)
        .first()
    )
    if student is None:
        return _error("الطالب مش موجود.", 404, "not_found")
    if not _student_in_scope(request, student):
        return _error("الطالب ده مش على فصول الحساب ده.", 403, "assistant_scope")

    if request.method == "POST":
        if _assistant(request) is not None:
            return _error("حساب المساعد مش بيعدّل بيانات الطلاب.", 403, "assistant_forbidden")
        body = _body(request)
        if body is None:
            return _error("طلب غير صالح.", 400, "bad_json")
        try:
            data = _student_from_body(body, instance=student)
        except ValueError as exc:
            return _invalid(str(exc))
        subjects = data.pop("group_ids", None)
        for field, value in data.items():
            setattr(student, field, value)
        student.save()
        if subjects is not None:
            _apply_subjects(student, subjects)
        return _json(
            {
                "ok": True,
                "message": f"تم تعديل بيانات {student.name}",
                "student": _student_row(student),
            }
        )

    key = services.month_key()
    payments = Payment.objects.filter(student=student).order_by("-date", "-id")[:20]
    records = (
        Attendance.objects.filter(student=student)
        .select_related("group")
        .order_by("-date", "-time", "-id")[:20]
    )
    return _json(
        {
            "center": _center_payload(),
            "month": _month_payload(key),
            "student": _student_row(student, key),
            "payments": [_payment_row(payment) for payment in payments],
            "attendance": [_attendance_row(record) for record in records],
            "paid_total": _money(services.student_paid_total(student)),
        }
    )
