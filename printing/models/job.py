from django.db import models
from django.utils import timezone

from center import labels
from printing.models.printer import DOCUMENT_CODES
from printing.models.printer import DOCUMENT_NUMBERS


class PrintJob(models.Model):
    """One attempt to print one document.

    A failed job keeps its document, so the manager can send it again instead
    of losing the page because the printer was switched off.
    """

    # Numbers in the database; the words come from center/labels.json.
    QUEUED = 1
    SENT = 2
    FAILED = 3
    STATUS_KIND = "print_job_status"
    STATUSES = labels.choices(STATUS_KIND)
    STATUS_CODES = {QUEUED: "queued", SENT: "sent", FAILED: "failed"}
    STATUS_NUMBERS = {code: number for number, code in STATUS_CODES.items()}

    printer = models.ForeignKey("printing.Printer", on_delete=models.SET_NULL, null=True, related_name="jobs")
    printer_name = models.CharField("اسم الطابعة وقت الطبع", max_length=80, blank=True)
    document_type = models.PositiveSmallIntegerField(
        "نوع المستند", choices=[], null=True, blank=True
    )
    title = models.CharField("العنوان", max_length=120, blank=True)
    status = models.PositiveSmallIntegerField("الحالة", choices=STATUSES, default=FAILED)
    error = models.TextField("الخطأ", blank=True)
    created_at = models.DateTimeField("الوقت", default=timezone.now)
    printed_at = models.DateTimeField("وقت الطبع", null=True, blank=True)
    requested_by = models.CharField("طلبها", max_length=60, blank=True)
    document = models.FileField("المستند", upload_to="prints/", blank=True)

    class Meta:
        verbose_name = "عملية طبع"
        verbose_name_plural = "عمليات الطبع"
        ordering = ["-created_at"]

    def __init__(self, *args, **kwargs):
        status = kwargs.get("status")
        if isinstance(status, str):
            kwargs["status"] = PrintJob.STATUS_NUMBERS.get(status, PrintJob.FAILED)
        document = kwargs.get("document_type")
        if isinstance(document, str):
            kwargs["document_type"] = DOCUMENT_NUMBERS.get(document.strip())
        super().__init__(*args, **kwargs)

    @property
    def status_code(self):
        """The word the app and the old code use for the stored number."""
        return PrintJob.STATUS_CODES.get(self.status, "")

    @property
    def document_code(self):
        return DOCUMENT_CODES.get(self.document_type, "")

    def __str__(self):
        return "%s — %s" % (self.title or self.document_code, self.get_status_display())
