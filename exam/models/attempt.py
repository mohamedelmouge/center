"""One student's sitting of one exam."""
from django.db import models
from django.utils import timezone

OPEN = "open"
SUBMITTED = "submitted"
GRADED = "graded"
STATUS_CHOICES = [
    (OPEN, "شغّال"),
    (SUBMITTED, "اتسلّم"),
    (GRADED, "اتصحح"),
]


class Attempt(models.Model):
    """A sitting, with the clock the server keeps for it.

    Nothing here is taken from the phone: started_at and deadline_at are set by
    the server when the sitting starts, and every answer is checked against
    them, so changing the phone's clock changes nothing.
    """

    exam = models.ForeignKey("exam.Exam", verbose_name="الامتحان", on_delete=models.CASCADE, related_name="attempts")
    student = models.ForeignKey("student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="attempts")
    status = models.CharField("الحالة", max_length=10, choices=STATUS_CHOICES, default=OPEN)
    started_at = models.DateTimeField("بدأ", default=timezone.now)
    deadline_at = models.DateTimeField("آخر وقت للإجابة")
    submitted_at = models.DateTimeField("اتسلّم", null=True, blank=True)
    score = models.DecimalField("الدرجة", max_digits=6, decimal_places=2, null=True, blank=True)
    total = models.DecimalField("من", max_digits=6, decimal_places=2, null=True, blank=True)
    late = models.BooleanField("اتسلّم بعد الوقت", default=False)
    order = models.JSONField("ترتيب الأسئلة", default=list, blank=True)

    class Meta:
        ordering = ("-started_at", "-id")
        verbose_name = "محاولة"
        verbose_name_plural = "المحاولات"
        constraints = [
            models.UniqueConstraint(fields=["exam", "student"], name="uniq_attempt_exam_student")
        ]
        indexes = [models.Index(fields=["status", "deadline_at"], name="idx_attempt_status_deadline")]

    def __str__(self):
        return f"{self.student} - {self.exam}"

    def seconds_left(self, now=None):
        now = now or timezone.now()
        return max(0, int((self.deadline_at - now).total_seconds()))

    def is_open(self, now=None):
        return self.status == OPEN and self.seconds_left(now) > 0

    def paper_points(self, question_id):
        """What this question is worth on this exam."""
        from decimal import Decimal

        row = self.exam.paper.filter(question_id=question_id).first()
        return row.points if row else Decimal("0")
