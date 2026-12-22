"""Data model for the education-center manager.

All application data is stored in the database: the center's own details,
stages, teachers, groups, students, attendance, payments, exams, grades,
expenses and extra revenues. Nothing here is a demo constant.
"""
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class Reference(models.Model):
    """Lookup rows kept in the database (weekday names, month names)."""

    KIND_WEEKDAY = "weekday"
    KIND_MONTH = "month"

    kind = models.CharField("النوع", max_length=20)
    key = models.CharField("المفتاح", max_length=10)
    label = models.CharField("الاسم", max_length=60)
    sort = models.PositiveIntegerField("الترتيب", default=0)

    class Meta:
        ordering = ("kind", "sort")
        verbose_name = "بيان مرجعي"
        verbose_name_plural = "بيانات مرجعية"
        constraints = [
            models.UniqueConstraint(fields=["kind", "key"], name="uniq_reference_kind_key")
        ]

    def __str__(self):
        return self.label


class Center(models.Model):
    """The center's own settings. A single row, created on first use."""

    name = models.CharField("اسم السنتر", max_length=120, blank=True)
    owner = models.CharField("اسم المدير", max_length=120, blank=True)
    currency = models.CharField("العملة", max_length=20, blank=True)
    code_start = models.PositiveIntegerField("أول كود للطلاب", default=1001)
    phone_code = models.CharField("كود الدولة للموبايل", max_length=6, default="20")
    demo_data = models.BooleanField("بيانات تجريبية محمّلة", default=False)
    api_base = models.CharField(
        "عنوان السيرفر للتطبيق",
        max_length=120,
        default="http://192.168.1.6:8000",
        blank=True,
        help_text="العنوان اللي التطبيق بيكلم بيه السيرفر. التطبيق بياخده من هنا بس، ومفيش خانة لتغييره على الموبايل.",
    )

    class Meta:
        verbose_name = "بيانات السنتر"
        verbose_name_plural = "بيانات السنتر"

    def __str__(self):
        return self.name or "بيانات السنتر"

    @classmethod
    def get(cls):
        obj, _created = cls.objects.get_or_create(pk=1)
        return obj


class Stage(models.Model):
    name = models.CharField("المرحلة", max_length=80)
    sort = models.PositiveIntegerField("الترتيب", default=0)

    class Meta:
        ordering = ("sort", "id")
        verbose_name = "مرحلة"
        verbose_name_plural = "المراحل"

    def __str__(self):
        return self.name


class Teacher(models.Model):
    name = models.CharField("الاسم", max_length=120)
    subject = models.CharField("المادة", max_length=80, blank=True)
    phone = models.CharField("الموبايل", max_length=30, blank=True)
    session_pay = models.DecimalField("أجر الحصة", max_digits=10, decimal_places=2, default=Decimal("0"))

    class Meta:
        ordering = ("name",)
        verbose_name = "مدرس"
        verbose_name_plural = "المدرسون"

    def __str__(self):
        return self.name


class Group(models.Model):
    name = models.CharField("اسم المجموعة", max_length=120)
    code = models.CharField(
        "كود المجموعة",
        max_length=12,
        unique=True,
        blank=True,
        help_text="بيتحط في باركود الطالب بعد #، مثال 1001#G3. حروف وأرقام إنجليزي، من غير #.",
    )
    stage = models.ForeignKey(Stage, verbose_name="المرحلة", on_delete=models.SET_NULL, null=True, blank=True)
    teacher = models.ForeignKey(Teacher, verbose_name="المدرس", on_delete=models.SET_NULL, null=True, blank=True, related_name="groups")
    sessions_per_month = models.PositiveIntegerField("حصص الشهر", default=8)
    session_price = models.DecimalField("سعر الحصة", max_digits=10, decimal_places=2, default=Decimal("0"))
    monthly_fee = models.DecimalField("اشتراك الشهر", max_digits=10, decimal_places=2, default=Decimal("0"))
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "مجموعة"
        verbose_name_plural = "المجموعات"

    def __str__(self):
        return self.name

    # The timetable lives in Schedule (one row per weekly lesson). These read it
    # so every screen shows the schedule without keeping a copy of it.
    def schedule_rows(self):
        return list(self.schedule.select_related("weekday").order_by("weekday__sort", "time"))

    def weekday_keys(self):
        return [row.weekday.key for row in self.schedule_rows()]

    def weekday_labels(self):
        return [row.weekday.label for row in self.schedule_rows()]

    @property
    def time(self):
        """Earliest lesson of the week, so old screens keep working."""
        rows = [row.time for row in self.schedule_rows() if row.time]
        return min(rows) if rows else None

    def schedule_text(self):
        return " · ".join(
            (row.weekday.label + " " + (row.time.strftime("%H:%M") if row.time else "")).strip()
            for row in self.schedule_rows()
        )

    @classmethod
    def next_code(cls):
        """A short unused code: G1, G2, ... It is the part after # in a card barcode."""
        taken = set(cls.objects.values_list("code", flat=True))
        number = 1
        while f"G{number}" in taken:
            number += 1
        return f"G{number}"

    def save(self, *args, **kwargs):
        # Every group needs a code, because every card barcode ends with one.
        if not self.code:
            self.code = Group.next_code()
            update_fields = kwargs.get("update_fields")
            if update_fields:
                kwargs["update_fields"] = set(update_fields) | {"code"}
        super().save(*args, **kwargs)


class Schedule(models.Model):
    """One weekly lesson of one group.

    A group is a subject for one stage, and the center runs two lessons of every
    subject a week, so a group normally has exactly two rows here. The day and
    the time live in this table only; nothing else keeps a copy of them.
    """

    group = models.ForeignKey(
        Group, verbose_name="المجموعة", on_delete=models.CASCADE, related_name="schedule"
    )
    weekday = models.ForeignKey(
        Reference,
        verbose_name="اليوم",
        on_delete=models.PROTECT,
        related_name="schedule_rows",
        limit_choices_to={"kind": Reference.KIND_WEEKDAY},
    )
    time = models.TimeField("الميعاد", null=True, blank=True)
    room = models.CharField("القاعة", max_length=40, blank=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("group", "weekday__sort", "time")
        verbose_name = "ميعاد حصة"
        verbose_name_plural = "مواعيد الحصص"
        constraints = [
            models.UniqueConstraint(fields=["group", "weekday"], name="uniq_schedule_group_day")
        ]

    def __str__(self):
        return f"{self.group} — {self.weekday.label}"


class Student(models.Model):
    PAY_MONTH = "month"
    PAY_SESSION = "session"
    PAY_CHOICES = [(PAY_MONTH, "شهري"), (PAY_SESSION, "بالحصة")]

    code = models.CharField("الكود", max_length=30, unique=True)
    name = models.CharField("الاسم", max_length=120)
    group = models.ForeignKey(Group, verbose_name="المجموعة", on_delete=models.SET_NULL, null=True, blank=True, related_name="students")
    phone = models.CharField("موبايل الطالب", max_length=30, blank=True)
    guardian_phone = models.CharField("موبايل ولي الأمر", max_length=30, blank=True)
    pay_type = models.CharField("نوع الدفع", max_length=10, choices=PAY_CHOICES, default=PAY_MONTH)
    session_price = models.DecimalField("قيمة الحصة", max_digits=10, decimal_places=2, default=Decimal("0"))
    monthly_fee = models.DecimalField("اشتراك الشهر", max_digits=10, decimal_places=2, default=Decimal("0"))
    paid_through = models.CharField("مدفوع حتى شهر", max_length=7, blank=True, help_text="YYYY-MM")
    active = models.BooleanField("نشط", default=True)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="حساب الدخول",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="student_profile",
        help_text="حساب الدخول اللي الطالب بيدخل بيه على نسخته. من غير حساب، الطالب مش بيقدر يدخل.",
    )
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "طالب"
        verbose_name_plural = "الطلاب"

    def __str__(self):
        return self.name

    def initial(self):
        return (self.name or "?").strip()[:1]

    def groups_list(self):
        """The subjects this student is enrolled in, the main one first.

        ``Student.group`` is the main subject (the one a plain card without
        ``#`` marks). The enrollments are the subjects he actually attends, and
        every screen that lists a group's students reads them.
        """
        rows = [
            row.group
            for row in self.enrollments.all()
            if row.active and row.group_id
        ]
        if not rows and self.group_id:
            return [self.group]
        return rows

    @property
    def monthly_due(self):
        """What this student's month costs in total: every subject added up."""
        rows = self.enrollments.filter(active=True).select_related("group")
        if not rows.exists():
            return self.main_due
        return sum((row.due for row in rows), Decimal("0"))

    @property
    def main_due(self):
        """The main subject's price: his own amount, else the subject's price."""
        if self.monthly_fee:
            return self.monthly_fee
        if self.group and self.group.monthly_fee:
            return self.group.monthly_fee
        return Decimal("0")

    def save(self, *args, **kwargs):
        """Every student is enrolled in his main subject, whoever created him.

        The web form and the app write the enrollments themselves; this is the
        safety net for a client built before subjects existed, so a student it
        adds is never invisible on the group's own screen.
        """
        super().save(*args, **kwargs)
        if not self.group_id:
            return
        enrollment, _created = Enrollment.objects.get_or_create(
            student=self, group_id=self.group_id
        )
        # his own amount, when it differs from the subject's price, is the
        # amount his main subject's month costs him.
        own = self.monthly_fee or Decimal("0")
        if own and self.group and own != self.group.monthly_fee and enrollment.fee is None:
            enrollment.fee = own
            enrollment.save(update_fields=["fee"])


class Enrollment(models.Model):
    """A student sits in this group.

    A student can be in more than one group - one per subject he actually attends -
    and each of those is what the barcode ``<student code>#<group code>`` means.
    ``Student.group`` stays as the main group so the fee and report code keeps
    working unchanged.

    The month is paid per subject, so the amount of this student's subscription
    in this subject lives here when it differs from the subject's own price.
    """

    student = models.ForeignKey(
        Student, verbose_name="الطالب", on_delete=models.CASCADE, related_name="enrollments"
    )
    group = models.ForeignKey(
        Group, verbose_name="المجموعة", on_delete=models.CASCADE, related_name="enrollments"
    )
    fee = models.DecimalField(
        "اشتراك الطالب في المادة",
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="اتركه فاضي والمادة تاخد اشتراكها اللي في إعدادات المجموعة.",
    )
    active = models.BooleanField("مفعّل", default=True)
    created_at = models.DateTimeField("تاريخ التسجيل", auto_now_add=True)

    class Meta:
        ordering = ("student", "group")
        verbose_name = "تسجيل في مجموعة"
        verbose_name_plural = "تسجيلات المجموعات"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "group"], name="uniq_enrollment_student_group"
            )
        ]

    def __str__(self):
        return f"{self.student} — {self.group}"

    @property
    def barcode(self):
        return f"{self.student.code}#{self.group.code}"

    @property
    def due(self):
        """What this student pays for this subject's month."""
        if self.fee is not None:
            return self.fee
        if self.group and self.group.monthly_fee:
            return self.group.monthly_fee
        return self.student.monthly_fee or Decimal("0")


class Subscription(models.Model):
    """A student's monthly subscription in one subject.

    The center bills by the month and by the subject: a student in two subjects
    pays two subscriptions, and each of them is its own row, so the history of
    who paid which month in which subject stays readable.
    """

    student = models.ForeignKey(
        Student, verbose_name="الطالب", on_delete=models.CASCADE, related_name="subscriptions"
    )
    group = models.ForeignKey(
        Group,
        verbose_name="المادة",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="subscriptions",
        help_text="المادة اللي الاشتراك ده عليها. فاضي في صفوف قديمة اتسجلت قبل ما الاشتراك يبقى لكل مادة.",
    )
    month = models.CharField("الشهر", max_length=7, help_text="YYYY-MM")
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    paid_on = models.DateField("تاريخ الدفع", null=True, blank=True)
    sessions_allowed = models.PositiveIntegerField("حصص الشهر", default=8)
    note = models.CharField("ملاحظة", max_length=120, blank=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("-month", "student")
        verbose_name = "اشتراك شهر"
        verbose_name_plural = "اشتراكات الشهور"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "group", "month"], name="uniq_subscription_student_group_month"
            )
        ]

    def __str__(self):
        subject = f" — {self.group}" if self.group_id else ""
        return f"{self.student}{subject} — {self.month}"


class Video(models.Model):
    """A video the center shares with its students.

    The center pastes a link (YouTube, Drive, anything that plays in a browser)
    and it shows up in the student app on every phone without touching a phone:
    the list lives here, the app reads it, and the video itself is played by the
    phone's own browser or player, never inside this app.
    """

    title = models.CharField("العنوان", max_length=160)
    url = models.URLField("اللينك", max_length=500)
    note = models.CharField("وصف قصير", max_length=200, blank=True)
    active = models.BooleanField("ظاهر للطلبة", default=True)
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name = "فيديو"
        verbose_name_plural = "فيديوهات الطلبة"

    def __str__(self):
        return self.title


class Assistant(models.Model):
    """An account that works the counter: attendance and collecting, nothing else.

    The manager creates it from the accounts screen and can point it at the
    classes that assistant works on. An empty list means every class. What the
    account may do is decided in the API, not here: attendance, a scanned card
    to collect a subscription, and the read-only student and class lists.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.CASCADE,
        related_name="assistant_profile",
    )
    groups = models.ManyToManyField(
        Group,
        verbose_name="الفصول",
        blank=True,
        related_name="assistants",
        help_text="الفصول اللي المساعد بيشتغل عليها. من غير اختيار = كل الفصول.",
    )
    shift_start = models.TimeField(
        "بداية الشغل",
        null=True,
        blank=True,
        help_text="لو محدد، أي حضور بعده بيتحسب تأخير. سيبه فاضي = من غير حساب تأخير.",
    )
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        verbose_name = "مساعد"
        verbose_name_plural = "المساعدون"

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    def group_ids(self):
        return set(self.groups.values_list("pk", flat=True))

    def sees_group(self, group):
        """Every class when nothing was picked, otherwise only the picked ones."""
        ids = self.group_ids()
        if not ids:
            return True
        return group is not None and group.pk in ids


class AssistantShift(models.Model):
    """One stretch of work: the moment the assistant pressed حضور and انصراف.

    A day can hold more than one row — he goes home and comes back. ``work_date``
    is the local calendar day of the check-in, so the log and the monthly figure
    follow the clock on the wall, not UTC. A row with no check-out is still open:
    the assistant forgot to press انصراف, and the month figure says so instead
    of inventing an end time.
    """

    assistant = models.ForeignKey(
        Assistant,
        verbose_name="المساعد",
        on_delete=models.CASCADE,
        related_name="shifts",
    )
    work_date = models.DateField("اليوم", db_index=True)
    checked_in_at = models.DateTimeField("وقت الحضور")
    checked_out_at = models.DateTimeField("وقت الانصراف", null=True, blank=True)
    device = models.CharField("الجهاز", max_length=60, blank=True)
    note = models.CharField("ملاحظة", max_length=200, blank=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("-work_date", "-checked_in_at")
        verbose_name = "حضور مساعد"
        verbose_name_plural = "حضور المساعدين"
        indexes = [models.Index(fields=["assistant", "work_date"], name="shift_assist_day")]

    def __str__(self):
        return f"{self.assistant} — {self.work_date}"

    @property
    def is_open(self):
        return self.checked_out_at is None

    def minutes(self):
        """Minutes between the two presses; 0 while the row is still open."""
        if self.checked_in_at is None or self.checked_out_at is None:
            return 0
        return max(0, int((self.checked_out_at - self.checked_in_at).total_seconds() // 60))

    def in_clock(self):
        return timezone.localtime(self.checked_in_at).strftime("%H:%M")

    def out_clock(self):
        if self.checked_out_at is None:
            return ""
        return timezone.localtime(self.checked_out_at).strftime("%H:%M")


class AssistantMonthNotice(models.Model):
    """One row per assistant per month: the month-end notice was already sent.

    The notice itself lives in ``Notice`` like every other message the app
    shows. This row is what stops the same month from being announced twice
    when the manager opens the app ten times on the first day.
    """

    assistant = models.ForeignKey(
        Assistant,
        verbose_name="المساعد",
        on_delete=models.CASCADE,
        related_name="month_notices",
    )
    month = models.CharField("الشهر", max_length=7)
    notice = models.ForeignKey(
        "Notice",
        verbose_name="الإشعار",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assistant_months",
    )
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("-month",)
        verbose_name = "إشعار شهر مساعد"
        verbose_name_plural = "إشعارات شهور المساعدين"
        constraints = [
            models.UniqueConstraint(fields=["assistant", "month"], name="one_notice_per_assistant_month")
        ]

    def __str__(self):
        return f"{self.assistant} — {self.month}"


class ApiToken(models.Model):
    """A device token for the student app.

    One row per signed-in phone. The token belongs to a Django account, and the
    app's access is decided from that account's Student row, never from
    anything the request sends.
    """

    key = models.CharField("المفتاح", max_length=64, unique=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.CASCADE,
        related_name="api_tokens",
    )
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)
    last_used_at = models.DateTimeField("آخر استخدام", null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "مفتاح تطبيق"
        verbose_name_plural = "مفاتيح التطبيق"

    def __str__(self):
        return f"{self.user} — {self.created_at:%Y-%m-%d %H:%M}"


class Session(models.Model):
    """One lesson of one group on one day.

    The slot is what makes a group that meets twice in a day two different
    lessons instead of one, and it is the thing attendance is unique against.
    """

    group = models.ForeignKey(
        Group, verbose_name="المجموعة", on_delete=models.CASCADE, related_name="sessions"
    )
    date = models.DateField("التاريخ")
    slot = models.PositiveSmallIntegerField("رقم الحصة في اليوم", default=1)
    starts_at = models.TimeField("بداية الحصة", null=True, blank=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("-date", "slot")
        verbose_name = "حصة"
        verbose_name_plural = "الحصص"
        constraints = [
            models.UniqueConstraint(
                fields=["group", "date", "slot"], name="uniq_session_group_date_slot"
            )
        ]

    def __str__(self):
        return f"{self.group} — {self.date} — حصة {self.slot}"


class Attendance(models.Model):
    STATUS_PRESENT = "present"
    STATUS_MAKEUP = "makeup"
    STATUS_CHOICES = [(STATUS_PRESENT, "حضور"), (STATUS_MAKEUP, "تعويض")]

    student = models.ForeignKey(Student, verbose_name="الطالب", on_delete=models.CASCADE, related_name="attendance")
    group = models.ForeignKey(Group, verbose_name="المجموعة", on_delete=models.SET_NULL, null=True, blank=True, related_name="attendance")
    session = models.ForeignKey(
        Session,
        verbose_name="الحصة",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="attendance",
    )
    date = models.DateField("التاريخ")
    time = models.TimeField("الوقت", null=True, blank=True)
    status = models.CharField("الحالة", max_length=10, choices=STATUS_CHOICES, default=STATUS_PRESENT)
    collected = models.DecimalField("تحصيل الحصة", max_digits=10, decimal_places=2, default=Decimal("0"))

    class Meta:
        ordering = ("-date", "-time", "-id")
        verbose_name = "سجل حضور"
        verbose_name_plural = "سجلات الحضور"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "session"],
                condition=models.Q(session__isnull=False),
                name="uniq_attendance_student_session",
            )
        ]

    def __str__(self):
        return f"{self.student} - {self.date}"


class SyncMark(models.Model):
    """One attendance mark a phone sent, so a retry cannot record it twice.

    The client id is the phone's own id for that scan: the same scan re-sent after
    a dropped connection finds its row here and is answered instead of recorded
    again. Two different phones scanning the same student are kept apart by the
    uniqueness rule on the attendance row itself, not by this table.
    """

    OUTCOME_SYNCED = "synced"
    OUTCOME_DUPLICATE = "duplicate"
    OUTCOME_REJECTED = "rejected"

    client_id = models.CharField("معرّف التسجيل من الجهاز", max_length=64, unique=True)
    device = models.CharField("الجهاز", max_length=40, blank=True)
    attendance = models.ForeignKey(
        Attendance,
        verbose_name="سجل الحضور",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sync_marks",
    )
    outcome = models.CharField("النتيجة", max_length=12, blank=True)
    created_at = models.DateTimeField("وقت الاستلام", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "تسجيل من جهاز"
        verbose_name_plural = "تسجيلات الأجهزة"

    def __str__(self):
        return f"{self.client_id} — {self.outcome}"


class Notice(models.Model):
    """A numbered message for the management app.

    ``seq`` is the number the phone asks after: "give me everything after 12".
    Nothing is re-sent, and the number is the database's own, so two phones can
    never disagree about the order.
    """

    KIND_SYNC = "sync"
    KIND_REJECTED = "rejected"
    KIND_PAYMENT = "payment"
    KIND_ENROLL = "enroll"
    KIND_ASSISTANT_MONTH = "assistant_month"

    seq = models.BigAutoField(primary_key=True)
    kind = models.CharField("النوع", max_length=16, blank=True)
    title = models.CharField("العنوان", max_length=160)
    body = models.CharField("التفاصيل", max_length=400, blank=True)
    created_at = models.DateTimeField("وقت الإنشاء", auto_now_add=True)

    class Meta:
        ordering = ("seq",)
        verbose_name = "رسالة"
        verbose_name_plural = "الرسايل"

    def __str__(self):
        return f"{self.seq} — {self.title}"


class NoticeRead(models.Model):
    """How far this manager has read. Kept on the server, not on the phone."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.CASCADE,
        related_name="notice_read",
    )
    up_to = models.BigIntegerField("مقروء حتى رقم", default=0)
    updated_at = models.DateTimeField("آخر تحديث", auto_now=True)

    class Meta:
        verbose_name = "آخر قراءة"
        verbose_name_plural = "آخر قراءة"

    def __str__(self):
        return f"{self.user} — {self.up_to}"


class Payment(models.Model):
    KIND_MONTH = "month"
    KIND_SESSION = "session"
    KIND_OTHER = "other"
    KIND_CHOICES = [(KIND_MONTH, "اشتراك شهر"), (KIND_SESSION, "حصة"), (KIND_OTHER, "أخرى")]

    student = models.ForeignKey(Student, verbose_name="الطالب", on_delete=models.CASCADE, related_name="payments")
    date = models.DateField("التاريخ")
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    kind = models.CharField("النوع", max_length=10, choices=KIND_CHOICES, default=KIND_MONTH)
    note = models.CharField("ملاحظة", max_length=200, blank=True)

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "دفعة"
        verbose_name_plural = "الدفعات"

    def __str__(self):
        return f"{self.student} - {self.amount}"


class Exam(models.Model):
    group = models.ForeignKey(Group, verbose_name="المجموعة", on_delete=models.CASCADE, related_name="exams")
    title = models.CharField("عنوان الامتحان", max_length=120)
    date = models.DateField("التاريخ")
    max_score = models.DecimalField("الدرجة من", max_digits=6, decimal_places=2, default=Decimal("20"))

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "امتحان"
        verbose_name_plural = "الامتحانات"

    def __str__(self):
        return self.title


class Grade(models.Model):
    exam = models.ForeignKey(Exam, verbose_name="الامتحان", on_delete=models.CASCADE, related_name="grades")
    student = models.ForeignKey(Student, verbose_name="الطالب", on_delete=models.CASCADE, related_name="grades")
    score = models.DecimalField("الدرجة", max_digits=6, decimal_places=2, default=Decimal("0"))

    class Meta:
        ordering = ("-id",)
        verbose_name = "درجة"
        verbose_name_plural = "الدرجات"
        constraints = [
            models.UniqueConstraint(fields=["exam", "student"], name="uniq_grade_exam_student")
        ]

    def __str__(self):
        return f"{self.student} - {self.score}"


class Expense(models.Model):
    date = models.DateField("التاريخ")
    title = models.CharField("البيان", max_length=120)
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    category = models.CharField("التصنيف", max_length=60, blank=True)

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "مصروف"
        verbose_name_plural = "المصروفات"

    def __str__(self):
        return self.title


class Revenue(models.Model):
    date = models.DateField("التاريخ")
    title = models.CharField("البيان", max_length=120)
    amount = models.DecimalField("المبلغ", max_digits=10, decimal_places=2, default=Decimal("0"))
    category = models.CharField("التصنيف", max_length=60, blank=True)

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "إيراد"
        verbose_name_plural = "إيرادات إضافية"

    def __str__(self):
        return self.title


class Device(models.Model):
    """A phone that has talked to this server, as last seen."""

    key = models.CharField("معرّف الجهاز", max_length=80, unique=True)
    name = models.CharField("اسم الجهاز", max_length=120, blank=True)
    version_code = models.IntegerField("رقم النسخة", default=0)
    version_name = models.CharField("اسم النسخة", max_length=40, blank=True)
    pending = models.IntegerField("بانتظار المزامنة", default=0)
    address = models.CharField("العنوان", max_length=60, blank=True)
    last_seen = models.DateTimeField("آخر ظهور", auto_now=True)
    update_asked_at = models.DateTimeField("اتطلب منه تحديث", null=True, blank=True)

    class Meta:
        ordering = ("-last_seen",)
        verbose_name = "جهاز"
        verbose_name_plural = "الأجهزة"

    def __str__(self):
        return self.name or self.key
