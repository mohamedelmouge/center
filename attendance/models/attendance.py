from django.db import models

from center import labels


class Attendance(models.Model):
    # Numbers in the database; the words come from center/labels.json.
    STATUS_PRESENT = 1
    STATUS_MAKEUP = 2
    STATUS_KIND = "attendance_status"
    # What the phone and the web forms say; the number is what is stored.
    STATUS_CODES = {STATUS_PRESENT: "present", STATUS_MAKEUP: "makeup"}
    STATUS_CHOICES = labels.choices(STATUS_KIND)
    STATUS_NUMBERS = {code: number for number, code in STATUS_CODES.items()}

    student = models.ForeignKey("student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="attendance")
    group = models.ForeignKey("groupe.Group", verbose_name="المجموعة", on_delete=models.SET_NULL, null=True, blank=True, related_name="attendance")
    session = models.ForeignKey("api.Session",
        verbose_name="الحصة",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="attendance",
    )
    date = models.DateField("التاريخ", db_index=True)
    time = models.TimeField("الوقت", null=True, blank=True)
    status = models.PositiveSmallIntegerField("الحالة", choices=STATUS_CHOICES, default=STATUS_PRESENT)

    class Meta:
        ordering = ("-date", "-time", "-id")
        verbose_name = "سجل حضور"
        verbose_name_plural = "سجلات الحضور"
        constraints = [
            models.UniqueConstraint(
                fields=["student", "session"],
                condition=models.Q(session__isnull=False),
                name="attendance_uniq_student_session",
            )
        ]
        indexes = [
            # a month of one student, and one day of one class
            models.Index(fields=["student", "date"], name="attendance_student_date"),
            models.Index(fields=["group", "date"], name="attendance_group_date"),
        ]

    def __init__(self, *args, **kwargs):
        # A caller that still says status="present" gets the number for it.
        status = kwargs.get("status")
        if isinstance(status, str):
            kwargs["status"] = self.STATUS_NUMBERS.get(status.strip(), self.STATUS_PRESENT)
        super().__init__(*args, **kwargs)

    @property
    def status_code(self):
        """The word the phone and the older code use for the stored number."""
        return self.STATUS_CODES.get(self.status, "")

    def __str__(self):
        return f"{self.student} - {self.date}"

    @property
    def status_code(self):
        """The word the app uses for the stored number."""
        return self.STATUS_CODES.get(self.status, "")

    @property
    def status_label(self):
        """The word for the stored number, read from the one dictionary."""
        return labels.label(self.STATUS_KIND, self.status)
