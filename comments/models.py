"""Comments a parent can leave on a record, and the center's reply.

Read-only data, writable conversation: a comment hangs off one record (an
attendance row, a payment, a grade, a notice) and is always tied to the student
it is about, so the parent's own thread and the center's screen show the same
messages. ``client_id`` makes a queued offline comment safe to send twice.
"""
from django.conf import settings
from django.db import models

from center import labels

# Numbers in the database; the words come from center/labels.json.
ENTITY_ATTENDANCE = 1
ENTITY_PAYMENT = 2
ENTITY_GRADE = 3
ENTITY_NOTICE = 4
ENTITY_KIND = "comment_entity"
ENTITY_CHOICES = labels.choices(ENTITY_KIND)
ENTITY_CODES = {ENTITY_ATTENDANCE: "attendance", ENTITY_PAYMENT: "payment", ENTITY_GRADE: "grade", ENTITY_NOTICE: "notice"}
ENTITY_NUMBERS = {code: number for number, code in ENTITY_CODES.items()}

ROLE_PARENT = 1
ROLE_CENTER = 2
ROLE_KIND = "comment_author_role"
ROLE_CHOICES = labels.choices(ROLE_KIND)
ROLE_CODES = {ROLE_PARENT: "parent", ROLE_CENTER: "center"}
ROLE_NUMBERS = {code: number for number, code in ROLE_CODES.items()}


class Comment(models.Model):
    entity = models.PositiveSmallIntegerField("النوع", choices=ENTITY_CHOICES, db_index=True)
    entity_id = models.PositiveIntegerField("رقم السجل")
    student = models.ForeignKey(
        "student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="comments"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="الكاتب", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="comments",
    )
    author_role = models.PositiveSmallIntegerField("صفة الكاتب", choices=ROLE_CHOICES)
    body = models.CharField("النص", max_length=1000)
    client_id = models.CharField("معرّف من الجهاز", max_length=64, unique=True, null=True, blank=True)
    created_at = models.DateTimeField("الوقت", auto_now_add=True, db_index=True)
    read_by_center = models.BooleanField("اتقرأ في السنتر", default=False)
    read_by_parent = models.BooleanField("اتقرأ عند ولي الأمر", default=False)

    def __init__(self, *args, **kwargs):
        for field, numbers in (("entity", ENTITY_NUMBERS), ("author_role", ROLE_NUMBERS)):
            value = kwargs.get(field)
            if isinstance(value, str):
                kwargs[field] = numbers.get(value, kwargs.get(field))
        super().__init__(*args, **kwargs)

    @property
    def entity_code(self):
        return ENTITY_CODES.get(self.entity, "")

    @property
    def author_role_code(self):
        return ROLE_CODES.get(self.author_role, "")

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
