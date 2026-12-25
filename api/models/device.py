"""A phone that may talk to this server. Nothing else may.

The app registers itself on first launch and waits for the manager to approve
it. Until then every call it makes is refused. Revoking a device deletes its
tokens at once, so a stolen phone stops working on the next request.
"""
from django.db import models
from django.utils import timezone

from center import labels

# Numbers in the database; the words come from center/labels.json.
STATUS_PENDING = 1
STATUS_APPROVED = 2
STATUS_REVOKED = 3
STATUS_KIND = "device_status"
STATUS_CHOICES = labels.choices(STATUS_KIND)
STATUS_CODES = {STATUS_PENDING: "pending", STATUS_APPROVED: "approved", STATUS_REVOKED: "revoked"}
STATUS_NUMBERS = {code: number for number, code in STATUS_CODES.items()}


class Device(models.Model):
    key = models.CharField("معرّف الجهاز", max_length=80, unique=True)
    name = models.CharField("اسم الجهاز", max_length=120, blank=True)
    platform = models.CharField("النظام", max_length=20, blank=True, db_index=True)
    app = models.CharField("التطبيق", max_length=20, blank=True, default="manager", db_index=True)
    status = models.PositiveSmallIntegerField("الحالة", choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    version_code = models.IntegerField("رقم النسخة", default=0)
    version_name = models.CharField("اسم النسخة", max_length=40, blank=True)
    pending = models.IntegerField("بانتظار المزامنة", default=0)
    address = models.CharField("العنوان", max_length=60, blank=True)
    first_seen = models.DateTimeField("أول ظهور", auto_now_add=True)
    last_seen = models.DateTimeField("آخر ظهور", auto_now=True, db_index=True)
    approved_at = models.DateTimeField("وقت الموافقة", null=True, blank=True)
    approved_by = models.ForeignKey(
        "auth.User", verbose_name="وافق عليه", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="approved_devices",
    )
    update_asked_at = models.DateTimeField("اتطلب منه تحديث", null=True, blank=True)

    class Meta:
        ordering = ("-last_seen",)
        verbose_name = "جهاز"
        verbose_name_plural = "الأجهزة"
        indexes = [models.Index(fields=["status", "app"], name="idx_device_status_app")]

    def __init__(self, *args, **kwargs):
        status = kwargs.get("status")
        if isinstance(status, str):
            kwargs["status"] = STATUS_NUMBERS.get(status, STATUS_PENDING)
        super().__init__(*args, **kwargs)

    @property
    def status_code(self):
        """The word the app and the old code use for the stored number."""
        return STATUS_CODES.get(self.status, "")

    def __str__(self):
        return self.name or self.key

    @property
    def approved(self):
        return self.status == STATUS_APPROVED

    def approve(self, user=None):
        self.status = STATUS_APPROVED
        self.approved_at = timezone.now()
        self.approved_by = user
        self.save(update_fields=["status", "approved_at", "approved_by", "last_seen"])

    def revoke(self):
        """Stop the phone and throw away every token it holds."""
        from api.models.token import ApiToken

        self.status = STATUS_REVOKED
        self.save(update_fields=["status", "last_seen"])
        ApiToken.objects.filter(device=self).delete()
