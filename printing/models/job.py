from django.db import models
from django.utils import timezone


class PrintJob(models.Model):
    """One attempt to print one document.

    A failed job keeps its document, so the manager can send it again instead
    of losing the page because the printer was switched off.
    """

    QUEUED = "queued"
    SENT = "sent"
    FAILED = "failed"
    STATUSES = [(QUEUED, "مستنية جهاز يبعتها"), (SENT, "اتبعتت"), (FAILED, "فشلت")]

    printer = models.ForeignKey("printing.Printer", on_delete=models.SET_NULL, null=True, related_name="jobs")
    printer_name = models.CharField("اسم الطابعة وقت الطبع", max_length=80, blank=True)
    document_type = models.CharField("نوع المستند", max_length=20, blank=True)
    title = models.CharField("العنوان", max_length=120, blank=True)
    status = models.CharField("الحالة", max_length=10, choices=STATUSES, default=FAILED)
    error = models.TextField("الخطأ", blank=True)
    created_at = models.DateTimeField("الوقت", default=timezone.now)
    printed_at = models.DateTimeField("وقت الطبع", null=True, blank=True)
    requested_by = models.CharField("طلبها", max_length=60, blank=True)
    document = models.FileField("المستند", upload_to="prints/", blank=True)

    class Meta:
        verbose_name = "عملية طبع"
        verbose_name_plural = "عمليات الطبع"
        ordering = ["-created_at"]

    def __str__(self):
        return "%s — %s" % (self.title or self.document_type, self.get_status_display())
