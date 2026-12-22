"""Comments a parent can leave on a record, and the center's reply.

Read-only data, writable conversation: a comment hangs off one record (an
attendance row, a payment, a grade, a notice) and is always tied to the student
it is about, so the parent's own thread and the center's screen show the same
messages. ``client_id`` makes a queued offline comment safe to send twice.
"""
from django.conf import settings
from django.db import models

ENTITY_ATTENDANCE = "attendance"
ENTITY_PAYMENT = "payment"
ENTITY_GRADE = "grade"
ENTITY_NOTICE = "notice"
ENTITY_CHOICES = [
    (ENTITY_ATTENDANCE, "حضور"),
    (ENTITY_PAYMENT, "دفعة"),
    (ENTITY_GRADE, "درجة"),
    (ENTITY_NOTICE, "إشعار"),
]

ROLE_PARENT = "parent"
ROLE_CENTER = "center"


class Comment(models.Model):
    entity = models.CharField("النوع", max_length=16, choices=ENTITY_CHOICES, db_index=True)
    entity_id = models.PositiveIntegerField("رقم السجل")
    student = models.ForeignKey(
        "student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="comments"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="الكاتب", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="comments",
    )
    author_role = models.CharField("صفة الكاتب", max_length=10, choices=[(ROLE_PARENT, "ولي أمر"), (ROLE_CENTER, "السنتر")])
    body = models.CharField("النص", max_length=1000)
    client_id = models.CharField("معرّف من الجهاز", max_length=64, unique=True, null=True, blank=True)
    created_at = models.DateTimeField("الوقت", auto_now_add=True, db_index=True)
    read_by_center = models.BooleanField("اتقرأ في السنتر", default=False)
    read_by_parent = models.BooleanField("اتقرأ عند ولي الأمر", default=False)

    class Meta:
        verbose_name = "تعليق"
        verbose_name_plural = "تعليقات"
        ordering = ("created_at", "id")
        indexes = [
            models.Index(fields=["entity", "entity_id"], name="idx_comment_entity"),
            models.Index(fields=["student", "-created_at"], name="idx_comment_student"),
        ]

    def __str__(self):
        return f"{self.get_entity_display()} #{self.entity_id}: {self.body[:40]}"
