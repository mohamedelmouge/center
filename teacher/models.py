from decimal import Decimal

from django.conf import settings
from django.db import models


class Teacher(models.Model):
    name = models.CharField("الاسم", max_length=120)
    # A teacher may have a login of his own: he then sees his classes and his
    # money, and nothing else in the center. A teacher without one is just a
    # row the manager keeps for the pay report.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="teacher_profile",
    )
    # The specialty points at the subject row, so the word is stored once.
    subject = models.ForeignKey(
        "groupe.Subject",
        verbose_name="المادة",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="teachers",
    )
    phone = models.CharField("الموبايل", max_length=30, blank=True)
    session_pay = models.DecimalField("أجر الحصة", max_digits=10, decimal_places=2, default=Decimal("0"))

    class Meta:
        ordering = ("name",)
        verbose_name = "مدرس"
        verbose_name_plural = "المدرسون"

    def __init__(self, *args, **kwargs):
        # A caller that passes the subject as text gets the row for it, so
        # fixtures and the seed keep saying Teacher(subject="رياضيات"). A real
        # Subject row is left alone: it is the value the field expects.
        subject = kwargs.get("subject")
        if isinstance(subject, str):
            kwargs.pop("subject")
        super().__init__(*args, **kwargs)
        if isinstance(subject, str) and subject.strip() and not self.subject_id:
            from groupe.models.subject import Subject

            self.subject = Subject.for_name(subject)

    def __str__(self):
        return self.name
