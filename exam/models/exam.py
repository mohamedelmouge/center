from decimal import Decimal

from django.db import models
from django.utils import timezone

from center import labels

# Numbers in the database; the words come from center/labels.json.
MANUAL = 1
ONLINE = 2
MODE_KIND = "exam_mode"
MODE_CHOICES = labels.choices(MODE_KIND)
MODE_CODES = {MANUAL: "manual", ONLINE: "online"}
MODE_NUMBERS = {code: number for number, code in MODE_CODES.items()}


class Exam(models.Model):
    group = models.ForeignKey("groupe.Group", verbose_name="المجموعة", on_delete=models.CASCADE, related_name="exams")
    title = models.CharField("عنوان الامتحان", max_length=120)
    date = models.DateField("التاريخ")
    max_score = models.DecimalField("الدرجة من", max_digits=6, decimal_places=2, default=Decimal("20"))

    # An online exam keeps its own clock and its own questions. A manual exam is
    # the old behaviour: the teacher writes the marks himself.
    mode = models.PositiveSmallIntegerField("النوع", choices=MODE_CHOICES, default=MANUAL)
    duration_minutes = models.PositiveIntegerField("المدة (دقيقة)", default=0)
    opens_at = models.DateTimeField("يفتح", null=True, blank=True)
    closes_at = models.DateTimeField("يقفل", null=True, blank=True)
    shuffle = models.BooleanField("ترتيب عشوائي للأسئلة", default=False)

    def __init__(self, *args, **kwargs):
        mode = kwargs.get("mode")
        if isinstance(mode, str):
            kwargs["mode"] = MODE_NUMBERS.get(mode, MANUAL)
        super().__init__(*args, **kwargs)

    @property
    def mode_code(self):
        """The word the app and the old code use for the stored number."""
        return MODE_CODES.get(self.mode, "")

    class Meta:
        ordering = ("-date", "-id")
        verbose_name = "امتحان"
        verbose_name_plural = "الامتحانات"

    def __str__(self):
        return self.title

    @property
    def is_online(self):
        return self.mode == ONLINE

    def open_now(self, now=None):
        """True when the center's clock says this exam may be sat right now."""
        now = now or timezone.now()
        if self.opens_at and now < self.opens_at:
            return False
        if self.closes_at and now > self.closes_at:
            return False
        return True

    def deadline_from(self, started_at):
        """When a sitting that began at `started_at` must be handed in.

        A duration of zero means what the form says it means: no clock. The
        sitting then ends when the manager closes the exam, and a sitting with
        neither a duration nor a closing time gets a horizon far enough away
        that the countdown on the phone never reaches it - the row still holds
        a real datetime, so nothing downstream has to know about "no deadline".
        """
        from datetime import timedelta

        if not self.duration_minutes:
            return self.closes_at or (started_at + timedelta(days=365 * 10))
        deadline = started_at + timedelta(minutes=self.duration_minutes)
        if self.closes_at and self.closes_at < deadline:
            return self.closes_at
        return deadline

    def paper_total(self):
        return sum((row.points for row in self.paper.all()), Decimal("0"))
