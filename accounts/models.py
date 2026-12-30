"""What happened at the door: every sign-in attempt, kept where he can read it."""
from django.conf import settings
from django.db import models

from center import labels


class LoginEvent(models.Model):
    """One sign-in attempt - the good ones and the refused ones.

    A refused attempt may have no account behind it (a mistyped name, or someone
    guessing), so the handle is kept as it was typed and the account is optional.
    """

    ROLE_MANAGER = 1
    ROLE_ASSISTANT = 2
    ROLE_STUDENT = 3
    ROLE_PARENT = 4
    ROLE_TEACHER = 6
    ROLE_UNKNOWN = 5
    ROLE_KIND = "login_role"
    ROLE_CHOICES = labels.choices(ROLE_KIND)

    RESULT_OK = 1
    RESULT_FAILED = 2
    RESULT_KIND = "login_result"
    RESULT_CHOICES = labels.choices(RESULT_KIND)

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="login_events",
    )
    handle = models.CharField("الاسم اللي اتكتب", max_length=120, blank=True)
    role = models.PositiveSmallIntegerField(
        "الدور", choices=ROLE_CHOICES, default=ROLE_UNKNOWN, db_index=True
    )
    result = models.PositiveSmallIntegerField("النتيجة", choices=RESULT_CHOICES, db_index=True)
    reason = models.CharField("السبب", max_length=40, blank=True)
    ip = models.CharField("العنوان", max_length=45, blank=True)
    device = models.CharField("الجهاز", max_length=120, blank=True)
    at = models.DateTimeField("الوقت", auto_now_add=True, db_index=True)

    class Meta:
        ordering = ("-at", "-id")
        verbose_name = "محاولة دخول"
        verbose_name_plural = "سجل الدخول"

    def __str__(self):
        return f"{self.handle} — {self.result}"

    @property
    def role_label(self):
        return labels.label(self.ROLE_KIND, self.role)

    @property
    def result_label(self):
        return labels.label(self.RESULT_KIND, self.result)

    @property
    def ok(self):
        return self.result == self.RESULT_OK


class PasswordState(models.Model):
    """Whether this account still has to choose its own password.

    A password the manager hands over is temporary: it is written here as "must
    change", and every screen except the one that changes it refuses to work
    until he does. The temporary password itself is never stored in clear.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.CASCADE,
        related_name="password_state",
    )
    must_change = models.BooleanField("لازم يتغير", default=False)
    changed_at = models.DateTimeField("آخر تغيير", null=True, blank=True)
    given_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="مين اللي اداه",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="passwords_given",
    )
    given_at = models.DateTimeField("وقت التسليم", null=True, blank=True)

    class Meta:
        verbose_name = "حالة كلمة السر"
        verbose_name_plural = "حالات كلمات السر"

    def __str__(self):
        return f"{self.user} — {'لازم يتغير' if self.must_change else 'تمام'}"


class AccountRequest(models.Model):
    """A person asking this center to link the account he made for himself.

    The account exists on its own before this row: it is the center's approval
    that opens its data. Until then the account reads nothing.
    """

    ROLE_STUDENT = "student"
    ROLE_TEACHER = "teacher"
    ROLE_ASSISTANT = "assistant"
    ROLE_CHOICES = [
        (ROLE_STUDENT, "طالب"),
        (ROLE_TEACHER, "مدرس"),
        (ROLE_ASSISTANT, "مساعد على الاستقبال"),
    ]

    STATUS_PENDING = "pending"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_CHOICES = [
        (STATUS_PENDING, "مستني موافقة"),
        (STATUS_APPROVED, "تمت الموافقة"),
        (STATUS_REJECTED, "مرفوض"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.CASCADE,
        related_name="account_requests",
    )
    role = models.CharField("عايز يكون", max_length=20, choices=ROLE_CHOICES)
    target = models.CharField("كود الطالب أو اسمه في السنتر", max_length=120, blank=True)
    note = models.CharField("ملاحظة", max_length=200, blank=True)
    status = models.CharField(
        "الحالة", max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True
    )
    created_at = models.DateTimeField("الوقت", auto_now_add=True, db_index=True)
    decided_at = models.DateTimeField("وقت القرار", null=True, blank=True)
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="قررها",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="account_requests_decided",
    )

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name = "طلب ربط حساب"
        verbose_name_plural = "طلبات ربط الحسابات"

    def __str__(self):
        return f"{self.user} — {self.get_role_display()}"


class AccountSecurity(models.Model):
    """The recovery code an account keeps, stored hashed.

    It is the only way back into an account whose password is forgotten, and it
    needs no manager and no email.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        verbose_name="الحساب",
        on_delete=models.CASCADE,
        related_name="account_security",
    )
    recovery_hash = models.CharField("كود الاسترجاع (مشفّر)", max_length=128, blank=True)
    created_at = models.DateTimeField("الوقت", auto_now_add=True)

    class Meta:
        verbose_name = "كود استرجاع"
        verbose_name_plural = "أكواد الاسترجاع"

    def __str__(self):
        return f"كود {self.user}"
