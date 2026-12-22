"""Parent accounts: one login for a parent, linked to one or more students, read-only."""
from django.conf import settings
from django.db import models


class ParentProfile(models.Model):
    """The parent behind a login. The phone is what the center searches by."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.CASCADE,
        related_name="parent_profile",
    )
    phone = models.CharField("الموبايل", max_length=20, blank=True, db_index=True)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)

    class Meta:
        verbose_name = "ولي أمر"
        verbose_name_plural = "أولياء الأمور"
        ordering = ("id",)

    def __str__(self):
        return self.user.get_full_name() or self.user.username


class ParentLink(models.Model):
    """One child of one parent. A parent can have several; a child can have two parents."""

    parent = models.ForeignKey(
        "parent.ParentProfile", verbose_name="ولي الأمر", on_delete=models.CASCADE, related_name="links"
    )
    student = models.ForeignKey(
        "student.Student", verbose_name="الطالب", on_delete=models.CASCADE, related_name="parent_links"
    )
    relation = models.CharField("صفة القرابة", max_length=20, blank=True)
    created_at = models.DateTimeField("تاريخ الربط", auto_now_add=True)

    class Meta:
        verbose_name = "ربط طالب بولي أمر"
        verbose_name_plural = "روابط أولياء الأمور"
        ordering = ("student__name",)
        constraints = [
            models.UniqueConstraint(fields=["parent", "student"], name="uniq_parent_student"),
        ]
        indexes = [models.Index(fields=["student"], name="idx_parentlink_student")]

    def __str__(self):
        return f"{self.parent} ← {self.student}"
