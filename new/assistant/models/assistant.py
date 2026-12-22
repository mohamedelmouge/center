from decimal import Decimal
from django.conf import settings
from django.db import models
from django.utils import timezone


class Assistant(models.Model):
    """An account that works the counter: attendance and collecting, nothing else.

    The manager creates it from the accounts screen and can point it at the
    classes that assistant works on. An empty list means every class. What the
    account may do is decided in the API, not here: attendance, a scanned card
    to collect a subscription, and the read-only student and class lists.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.CASCADE,
        related_name="assistant_profile",
    )
    groups = models.ManyToManyField("groupe.Group",
        verbose_name="الفصول",
        blank=True,
        related_name="assistants",
        help_text="الفصول اللي المساعد بيشتغل عليها. من غير اختيار = كل الفصول.",
    )
    shift_start = models.TimeField(
        "بداية الشغل",
        null=True,
        blank=True,
        help_text="لو محدد، أي حضور بعده بيتحسب تأخير. سيبه فاضي = من غير حساب تأخير.",
    )
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    class Meta:
        verbose_name = "مساعد"
        verbose_name_plural = "المساعدون"

    def __str__(self):
        return self.user.get_full_name() or self.user.username

    def group_ids(self):
        return set(self.groups.values_list("pk", flat=True))

    def sees_group(self, group):
        """Every class when nothing was picked, otherwise only the picked ones."""
        ids = self.group_ids()
        if not ids:
            return True
        return group is not None and group.pk in ids
