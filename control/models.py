"""The control side: the requests for a center, and where each center's file is.

This is the only data every install shares. It holds no students, no money and
no logins of any center - each center has its own file for that.
"""
from django.conf import settings
from django.db import models

from center import labels


class CenterRequest(models.Model):
    """Someone asking for a center. A row here is not a center yet."""

    STATE_PENDING = 1
    STATE_APPROVED = 2
    STATE_REJECTED = 3
    STATE_KIND = "request_state"
    STATE_CHOICES = labels.choices(STATE_KIND)

    name = models.CharField("اسم السنتر", max_length=120)
    owner_name = models.CharField("اسم صاحب السنتر", max_length=120)
    phone = models.CharField("الموبايل", max_length=30, db_index=True)
    note = models.CharField("ملاحظة", max_length=300, blank=True)
    state = models.PositiveSmallIntegerField(
        "الحالة", choices=STATE_CHOICES, default=STATE_PENDING, db_index=True
    )
    created_at = models.DateTimeField("وقت الطلب", auto_now_add=True)
    decided_at = models.DateTimeField("وقت القرار", null=True, blank=True)
    # The control file has no user table of its own to point at, and a row here
    # must never depend on a center's users, so the decider is kept by name.
    decided_by = models.CharField("اللي قرر", max_length=150, blank=True)

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name = "طلب سنتر"
        verbose_name_plural = "طلبات السناتر"

    def __str__(self):
        return f"{self.name} — {self.get_state_display()}"

    @property
    def pending(self):
        return self.state == self.STATE_PENDING


class CenterFile(models.Model):
    """One center that was approved: where its own database file lives."""

    slug = models.SlugField("المعرّف", max_length=40, unique=True)
    name = models.CharField("اسم السنتر", max_length=120)
    owner_username = models.CharField("حساب المدير", max_length=150)
    path = models.CharField("مسار الملف", max_length=300)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)
    request = models.OneToOneField(
        CenterRequest,
        verbose_name="الطلب",
        on_delete=models.PROTECT,
        related_name="center",
    )

    class Meta:
        ordering = ("name",)
        verbose_name = "سنتر"
        verbose_name_plural = "السناتر"

    def __str__(self):
        return f"{self.name} ({self.slug})"

    @property
    def size_bytes(self):
        import os

        try:
            return os.path.getsize(self.path)
        except OSError:
            return 0

    @property
    def size_label(self):
        size = self.size_bytes
        if not size:
            return "—"
        for unit, step in (("ميجا", 1024 * 1024), ("كيلو", 1024)):
            if size >= step:
                return f"{size / step:.1f} {unit}"
        return f"{size} بايت"


class StudentAccount(models.Model):
    """One student, across every center. Lives here, in the control file.

    This file is the most sensitive one in the system: it holds a person's name,
    phone and password for every center he uses. Nothing academic or financial is
    ever kept here - that stays in each center's own file.
    """

    name = models.CharField("الاسم", max_length=120)
    phone = models.CharField("الموبايل", max_length=30, unique=True)
    password = models.CharField("كلمة السر", max_length=200)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)
    last_login_at = models.DateTimeField("آخر دخول", null=True, blank=True)
    must_change = models.BooleanField("لازم يغير كلمة السر", default=False)
    active = models.BooleanField("مفتوح", default=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "حساب طالب"
        verbose_name_plural = "حسابات الطلاب"

    def __str__(self):
        return f"{self.name} — {self.phone}"

    def set_password(self, raw):
        from django.contrib.auth.hashers import make_password

        self.password = make_password(raw)

    def check_password(self, raw):
        from django.contrib.auth.hashers import check_password

        return check_password(raw, self.password)


class CenterListing(models.Model):
    """What a center chose to publish: its name, its area and its prices.

    Display data only. It is written by the center's own manager and read by a
    student searching for a center; it never carries a student, a payment or a
    grade.
    """

    center = models.OneToOneField(
        CenterFile, verbose_name="السنتر", on_delete=models.CASCADE, related_name="listing"
    )
    area = models.CharField("المنطقة", max_length=120, blank=True, db_index=True)
    subjects = models.JSONField(
        "المواد والأسعار", default=list, blank=True,
        help_text='[{"name": "رياضيات", "price": "400"}] - اللي السنتر عايز ينشره بس',
    )
    # Where the center is, so a student searching near him finds it. The cell is
    # stored at SEARCH_RESOLUTION (see control/search.py for why that one).
    lat = models.FloatField("خط العرض", null=True, blank=True)
    lng = models.FloatField("خط الطول", null=True, blank=True)
    h3_cell = models.CharField("خلية H3", max_length=20, blank=True, db_index=True)
    published = models.BooleanField("منشور", default=False, db_index=True)
    updated_at = models.DateTimeField("آخر تحديث", auto_now=True)

    class Meta:
        verbose_name = "بيانات منشورة"
        verbose_name_plural = "البيانات المنشورة"

    def __str__(self):
        return f"{self.center.name} — {'منشور' if self.published else 'مخفي'}"

    def save(self, *args, **kwargs):
        # the cell follows the coordinates; nothing else has to remember to set it
        from control import search

        self.h3_cell = search.cell_for(self.lat, self.lng)
        super().save(*args, **kwargs)


class EnrollmentRequest(models.Model):
    """A student asking to join a center. Nothing exists in the center yet."""

    STATE_PENDING = 1
    STATE_APPROVED = 2
    STATE_REJECTED = 3
    STATE_KIND = "request_state"
    STATE_CHOICES = labels.choices(STATE_KIND)

    account = models.ForeignKey(
        StudentAccount, verbose_name="الطالب", on_delete=models.CASCADE, related_name="requests"
    )
    center = models.ForeignKey(
        CenterFile, verbose_name="السنتر", on_delete=models.CASCADE, related_name="requests"
    )
    state = models.PositiveSmallIntegerField(
        "الحالة", choices=STATE_CHOICES, default=STATE_PENDING, db_index=True
    )
    note = models.CharField("ملاحظة الطالب", max_length=300, blank=True)
    created_at = models.DateTimeField("وقت الطلب", auto_now_add=True)
    decided_at = models.DateTimeField("وقت القرار", null=True, blank=True)
    student_id = models.PositiveIntegerField("رقم الطالب في السنتر", null=True, blank=True)

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name = "طلب انضمام"
        verbose_name_plural = "طلبات الانضمام"
        constraints = [
            models.UniqueConstraint(
                fields=["account", "center"], name="uniq_request_account_center"
            )
        ]

    def __str__(self):
        return f"{self.account} → {self.center} ({self.get_state_display()})"


class CentralToken(models.Model):
    """A phone signed in with a central student account.

    The key is stored hashed: a copy of this file does not hand anyone a working
    session. It is the phone's identity for the listing and the requests, and it
    is never the key a center's own API accepts.
    """

    account = models.ForeignKey(
        StudentAccount, verbose_name="الحساب", on_delete=models.CASCADE, related_name="tokens"
    )
    key_hash = models.CharField("بصمة المفتاح", max_length=64, unique=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)
    last_used_at = models.DateTimeField("آخر استخدام", null=True, blank=True)
    expires_at = models.DateTimeField("ينتهي في", db_index=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "مفتاح حساب طالب"
        verbose_name_plural = "مفاتيح حسابات الطلاب"

    def __str__(self):
        return f"{self.account} — {self.created_at:%Y-%m-%d %H:%M}"

    def expired(self, now=None):
        from django.utils import timezone

        return self.expires_at <= (now or timezone.now())
