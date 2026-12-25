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
