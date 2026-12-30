from datetime import time as clock_time
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction

from center import services
from center.models.center import Center
from center.models.reference import Reference
from center.models.stage import Stage
from exam.models.exam import Exam
from exam.models.grade import Grade
from groupe.models.group import Group
from groupe.models.schedule import Schedule
from money.models.category import Category
from money.models.expense import Expense
from payment.models.payment import Payment
from money.models.revenue import Revenue
from teacher.models import Teacher
from student.models.student import Student

def _demo_password():
    """A fresh password for the demo logins, made when they are created.

    Kept on the center row and shown to the manager, so it is never a fixed
    string anybody could read out of the code.
    """
    import secrets

    return secrets.token_urlsafe(6)


def _weekday_ref(day):
    return Reference.objects.filter(
        kind=Reference.KIND_WEEKDAY, key=str(services.js_weekday(day))
    ).first()


@transaction.atomic
def load_demo_data():
    if Student.objects.exists() or Group.objects.exists():
        return "البيانات موجودة بالفعل، امسح البيانات الأول لو عايز تحمّل النسخة التجريبية من جديد"

    center = Center.get()
    center.name = center.name or "أكاديمية النيل التعليمية"
    center.owner = center.owner or "خالد"
    center.currency = center.currency or "ج.م"
    center.phone_code = center.phone_code or "20"
    center.demo_data = True
    center.save()

    stages = {}
    for index, name in enumerate(["ابتدائي", "إعدادي", "ثانوي"]):
        stages[name] = Stage.objects.create(name=name, sort=index)

    teachers = [
        Teacher.objects.create(name="أ. محمود عبد الله", phone="01001234567", subject="رياضيات", session_pay=120),
        Teacher.objects.create(name="أ. سارة حسن", phone="01122334455", subject="لغة إنجليزية", session_pay=100),
        Teacher.objects.create(name="أ. كريم فؤاد", phone="01233445566", subject="فيزياء", session_pay=130),
    ]

    today = services.today()
    plan = [
        ("أولى ثانوي — رياضيات", "ثانوي", teachers[0], [today, today + timedelta(days=2)], "16:00", 8, 400),
        ("ثانية ثانوي — فيزياء", "ثانوي", teachers[2], [today + timedelta(days=1), today + timedelta(days=3)], "18:00", 8, 480),
        ("ثالثة إعدادي — إنجليزي", "إعدادي", teachers[1], [today, today + timedelta(days=4)], "15:00", 8, 350),
        ("خامسة ابتدائي — رياضيات", "ابتدائي", teachers[0], [today + timedelta(days=1), today + timedelta(days=5)], "14:00", 8, 300),
    ]
    groups = []
    for name, stage, teacher, days, time_text, per_month, fee in plan:
        hour, minute = (int(part) for part in time_text.split(":"))
        group = Group.objects.create(
            name=name,
            stage=stages[stage],
            teacher=teacher,
            sessions_per_month=per_month,
            monthly_fee=Decimal(fee),
        )
        for day in days:
            ref = _weekday_ref(day)
            if ref:
                Schedule.objects.get_or_create(
                    group=group, weekday=ref, defaults={"time": clock_time(hour, minute)}
                )
        groups.append(group)

    names = [
        ("أحمد محمد السيد", 0, False),
        ("مريم عادل فهمي", 0, True),
        ("يوسف طارق عبد الرحمن", 0, False),
        ("نور الدين مصطفى", 0, False),
        ("حبيبة أشرف كامل", 0, True),
        ("عمر شريف الديب", 1, False),
        ("سلمى إبراهيم راشد", 1, False),
        ("زياد حاتم النجار", 1, True),
        ("ملك أحمد عبد العال", 2, True),
        ("كريم وليد صابر", 2, False),
        ("رقية سامح الشريف", 2, True),
        ("طه حسام الجندي", 3, False),
        ("لينا مجدي رمضان", 3, True),
        ("مازن علاء الدين", 3, False),
    ]
    month = services.month_key(today)
    previous = services.month_key(today - timedelta(days=32))
    students = []
    for index, (name, group_index, paid) in enumerate(names):
        group = groups[group_index]
        student = Student.objects.create(
            code=str(center.code_start + index),
            name=name,
            group=group,
            phone="0100" + str(1000000 + index * 137),
            guardian_phone="0111" + str(2000000 + index * 211),
            paid_through=(month if paid else (previous if index % 5 == 3 else "")),
        )
        students.append(student)

    # today's sessions for the groups scheduled today
    for group in groups:
        if not group.schedule.filter(weekday__key=str(services.js_weekday(today))).exists():
            continue
        for student in group.students.all()[:3]:
            services.record_attendance(student, group, day=today)

    # a few earlier sessions this month
    for back in range(1, 7):
        day = today - timedelta(days=back * 2)
        for group in groups:
            if not group.schedule.filter(weekday__key=str(services.js_weekday(day))).exists():
                continue
            for index, student in enumerate(group.students.all()):
                if index % 5 == 4:
                    continue
                services.record_attendance(student, group, day=day)

    for student in students:
        if student.group is None:
            continue
        if student.paid_through == month:
            Payment.objects.create(
                student=student, date=today.replace(day=3), amount=student.group.monthly_fee,
                kind=Payment.KIND_MONTH, note=f"اشتراك شهر {services.month_label(month)}",
            )
        elif student.paid_through == previous:
            Payment.objects.create(
                student=student, date=today.replace(day=4) - timedelta(days=32), amount=student.group.monthly_fee,
                kind=Payment.KIND_MONTH, note=f"اشتراك شهر {services.month_label(previous)}",
            )

    exam = Exam.objects.create(group=groups[0], title="امتحان الوحدة الأولى", date=today, max_score=Decimal(20))
    for student, score in zip(groups[0].students.all(), [17, 19, 12, 15, 20]):
        Grade.objects.create(exam=exam, student=student, score=Decimal(score))

    Expense.objects.create(date=today.replace(day=1), title="إيجار القاعة", amount=Decimal(1200), category=Category.for_name("إيجار", Category.KIND_EXPENSE))
    Expense.objects.create(date=today.replace(day=5), title="طباعة مذكرات", amount=Decimal(420), category=Category.for_name("مستلزمات", Category.KIND_EXPENSE))
    Expense.objects.create(date=today.replace(day=8), title="كهرباء ومياه", amount=Decimal(610), category=Category.for_name("فواتير", Category.KIND_EXPENSE))
    Revenue.objects.create(date=today.replace(day=2), title="بيع مذكرة الرياضيات", amount=Decimal(300), category=Category.for_name("مذكرات", Category.KIND_REVENUE))

    demo_password = _demo_password()
    center = Center.get()
    center.demo_password = demo_password
    center.save(update_fields=["demo_password"])

    accounts = 0
    for student in students:
        if student.user_id:
            continue
        if get_user_model().objects.filter(username__iexact=student.code).exists():
            continue
        user = get_user_model().objects.create_user(
            username=student.code,
            password=demo_password,
            first_name=student.name[:150],
        )
        student.user = user
        student.save(update_fields=["user"])
        accounts += 1

    counts = services.counts()
    return (
        f"{counts['groups']} مجموعات، {counts['students']} طالب، "
        f"{counts['attendance']} سجل حضور، {counts['payments']} دفعة، "
        f"{accounts} حساب دخول للطلاب (كلمة المرور {demo_password})"
    )
