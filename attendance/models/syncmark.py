from django.db import models

from center import labels


class SyncMark(models.Model):
    """One attendance mark a phone sent, so a retry cannot record it twice.

    The client id is the phone's own id for that scan: the same scan re-sent after
    a dropped connection finds its row here and is answered instead of recorded
    again. Two different phones scanning the same student are kept apart by the
    uniqueness rule on the attendance row itself, not by this table.
    """

    # Stored as a number; the app keeps receiving the code it always received.
    OUTCOME_SYNCED = 1
    OUTCOME_DUPLICATE = 2
    OUTCOME_REJECTED = 3
    OUTCOME_KIND = "sync_outcome"
    OUTCOME_CHOICES = labels.choices(OUTCOME_KIND)
    OUTCOME_CODES = {
        OUTCOME_SYNCED: "synced",
        OUTCOME_DUPLICATE: "duplicate",
        OUTCOME_REJECTED: "rejected",
    }
    OUTCOME_NUMBERS = {code: number for number, code in OUTCOME_CODES.items()}

    client_id = models.CharField("معرّف التسجيل من الجهاز", max_length=64, unique=True)
    device = models.CharField("الجهاز", max_length=40, blank=True)
    attendance = models.ForeignKey("attendance.Attendance",
        verbose_name="سجل الحضور",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sync_marks",
    )
    outcome = models.PositiveSmallIntegerField(
        "النتيجة", choices=OUTCOME_CHOICES, blank=True, null=True
    )
    created_at = models.DateTimeField("وقت الاستلام", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "تسجيل من جهاز"
        verbose_name_plural = "تسجيلات الأجهزة"

    def __init__(self, *args, **kwargs):
        # A caller that still says outcome="synced" gets the number for it.
        outcome = kwargs.get("outcome")
        if isinstance(outcome, str):
            kwargs["outcome"] = self.OUTCOME_NUMBERS.get(outcome.strip())
        super().__init__(*args, **kwargs)

    def __str__(self):
        return f"{self.client_id} — {self.outcome_code}"

    @property
    def outcome_code(self):
        """The word the app and the older code use for the stored number."""
        return self.OUTCOME_CODES.get(self.outcome, "")

    @property
    def outcome_label(self):
        return labels.label(self.OUTCOME_KIND, self.outcome) if self.outcome else ""
