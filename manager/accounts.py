"""Sign-in, first-run setup, and the management of student logins.

Nothing here decides what a person may see: that is ``center.access``. These
views only create and check the accounts those roles read from the database.
"""
import logging

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.core.cache import cache
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .access import (
    NO_ROLE_MESSAGE,
    ROLE_MANAGER,
    ROLE_STUDENT,
    management_required,
    role_of,
)
from .forms import AssistantForm, LoginForm, ManagerSetupForm, StudentAccountForm, StudentPasswordForm
from .models import Assistant, Center, Student

logger = logging.getLogger(__name__)

# A short in-process brake on password guessing. LocMem cache is per process,
# so a multi-worker deployment should point CACHES at something shared.
FAIL_LIMIT = 8
FAIL_WINDOW = 15 * 60


def _fail_key(request, username):
    ip = request.META.get("REMOTE_ADDR", "")
    return f"login-fail:{ip}:{(username or '').strip().lower()}"


def _record_failure(key):
    try:
        cache.add(key, 0, FAIL_WINDOW)
        cache.incr(key)
    except ValueError:  # expired between add and incr
        cache.set(key, 1, FAIL_WINDOW)


def _safe_next(request):
    """Only follow a same-site path, never an absolute URL from the query string."""
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target.startswith("/") and not target.startswith("//"):
        return target
    return ""


def _landing_for(role):
    return "dashboard" if role == ROLE_MANAGER else "student_home"


def _any_manager_exists():
    return get_user_model().objects.filter(is_staff=True).exists()


# ---------------------------------------------------------------------------
# sign in / out
# ---------------------------------------------------------------------------
def login_view(request):
    current_role = role_of(request.user)
    if current_role:
        return redirect(_landing_for(current_role))
    if not _any_manager_exists():
        return redirect("setup")

    error = ""
    username = ""
    form = LoginForm(request.POST or None)
    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        key = _fail_key(request, username)
        if cache.get(key, 0) >= FAIL_LIMIT:
            error = "محاولات دخول كتير من نفس الجهاز. استنى ربع ساعة وجرب تاني."
        elif form.is_valid():
            user = authenticate(request, username=username, password=password)
            if user is None:
                # Django refuses a suspended account before we see it, so check
                # whether the password was right before saying which it is.
                suspended = (
                    get_user_model()
                    .objects.filter(username__iexact=username, is_active=False)
                    .first()
                )
                if suspended is not None and suspended.check_password(password):
                    error = "الحساب موقوف. كلّم إدارة السنتر."
                else:
                    _record_failure(key)
                    error = "اسم المستخدم أو كلمة المرور غلط."
            elif not user.is_active:
                error = "الحساب موقوف. كلّم إدارة السنتر."
            else:
                role = role_of(user)
                if role is None:
                    error = NO_ROLE_MESSAGE
                else:
                    cache.delete(key)
                    login(request, user)
                    target = _safe_next(request)
                    if target and (
                        (role == ROLE_MANAGER and target.startswith("/manage/"))
                        or (role == ROLE_STUDENT and target.startswith("/student/"))
                    ):
                        return redirect(target)
                    return redirect(_landing_for(role))
        else:
            error = "اكتب اسم المستخدم وكلمة المرور."
    return render(
        request,
        "center/login.html",
        {
            "form": form,
            "error": error,
            "username": username,
            "next": request.GET.get("next") or request.POST.get("next") or "",
            "center": Center.get(),
        },
    )


@require_POST
def logout_view(request):
    logout(request)
    return redirect("login")


# ---------------------------------------------------------------------------
# first run: the first management account
# ---------------------------------------------------------------------------
def setup_view(request):
    """Create the first manager. Closed for good as soon as one exists."""
    if _any_manager_exists():
        messages.info(request, "في حساب إدارة بالفعل. سجّل الدخول بيه.")
        return redirect("login")

    form = ManagerSetupForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            user = get_user_model().objects.create_user(
                username=form.cleaned_data["username"],
                password=form.cleaned_data["password1"],
                first_name=form.cleaned_data.get("name") or "",
            )
            user.is_staff = True
            user.is_superuser = True
            user.save(update_fields=["is_staff", "is_superuser", "first_name"])
            login(request, user)
            messages.success(request, "تم إنشاء حساب الإدارة. ابدأ من الإعدادات.")
            return redirect("dashboard")
        messages.error(request, "راجع البيانات المدخلة.")
    return render(request, "center/setup.html", {"form": form, "center": Center.get()})


# ---------------------------------------------------------------------------
# student logins (management side)
# ---------------------------------------------------------------------------
@management_required
def accounts_page(request):
    rows = []
    for student in Student.objects.select_related("group", "user").order_by("code"):
        rows.append(
            {
                "student": student,
                "account": student.user,
                "active": bool(student.user and student.user.is_active),
                "last_login": student.user.last_login if student.user else None,
                "form": StudentAccountForm(student=student),
            }
        )
    center = Center.get()
    demo_password = ""
    if center.demo_data:
        from .demo import DEMO_PASSWORD

        demo_password = DEMO_PASSWORD
    return render(
        request,
        "center/accounts.html",
        {
            "rows": rows,
            "with_account": sum(1 for row in rows if row["account"]),
            "suspended": sum(1 for row in rows if row["account"] and not row["active"]),
            "without_account": sum(1 for row in rows if not row["account"]),
            "password_form": StudentPasswordForm(),
            "demo_password": demo_password,
            "assistant_form": AssistantForm(),
            "assistants": [
                {
                    "profile": profile,
                    "user": profile.user,
                    "groups": profile.groups.order_by("name"),
                    "active": profile.user.is_active,
                    "last_login": profile.user.last_login,
                }
                for profile in Assistant.objects.select_related("user").prefetch_related("groups")
            ],
        },
    )


def _account_error(request, form):
    parts = []
    for field, errors in form.errors.items():
        label = form.fields[field].label if field in form.fields else field
        parts.append(f"{label}: {' '.join(errors)}")
    messages.error(request, " | ".join(parts) or "راجع البيانات المدخلة")


@require_POST
@management_required
def account_create(request):
    student = get_object_or_404(Student, pk=request.POST.get("student_id"))
    if student.user_id:
        messages.error(request, f"{student.name} عنده حساب دخول بالفعل. تقدر تغيّر كلمة المرور بدل ما تعمل حساب جديد.")
        return redirect("accounts")
    form = StudentAccountForm(request.POST, student=student)
    if not form.is_valid():
        _account_error(request, form)
        return redirect("accounts")
    with transaction.atomic():
        user = get_user_model().objects.create_user(
            username=form.cleaned_data["username"],
            password=form.cleaned_data["password"],
            first_name=student.name[:150],
        )
        student.user = user
        student.save(update_fields=["user"])
    messages.success(request, f"تم إنشاء حساب دخول للطالب {student.name} باسم {user.username}")
    return redirect("accounts")


@require_POST
@management_required
def account_password(request):
    student = get_object_or_404(Student, pk=request.POST.get("student_id"))
    if not student.user_id:
        messages.error(request, f"{student.name} مفيش له حساب دخول. اعمل حساب الأول.")
        return redirect("accounts")
    form = StudentPasswordForm(request.POST)
    if not form.is_valid():
        _account_error(request, form)
        return redirect("accounts")
    student.user.set_password(form.cleaned_data["password"])
    student.user.save(update_fields=["password"])
    messages.success(request, f"تم تغيير كلمة مرور {student.name}. أي جلسة مفتوحة بحسابه هتتقفل.")
    return redirect("accounts")


@require_POST
@management_required
def account_toggle(request):
    student = get_object_or_404(Student, pk=request.POST.get("student_id"))
    if not student.user_id:
        messages.error(request, f"{student.name} مفيش له حساب دخول.")
        return redirect("accounts")
    student.user.is_active = not student.user.is_active
    student.user.save(update_fields=["is_active"])
    state = "مفتوح" if student.user.is_active else "موقوف"
    messages.success(request, f"حساب {student.name} بقى {state}")
    return redirect("accounts")


@require_POST
@management_required
def account_delete(request):
    student = get_object_or_404(Student, pk=request.POST.get("student_id"))
    if not student.user_id:
        messages.error(request, f"{student.name} مفيش له حساب دخول.")
        return redirect("accounts")
    user = student.user
    name = student.name
    with transaction.atomic():
        student.user = None
        student.save(update_fields=["user"])
        user.delete()
    messages.success(request, f"تم حذف حساب دخول {name}. بيانات الطالب نفسه لسه موجودة.")
    return redirect("accounts")


@require_POST
@management_required
def assistant_create(request):
    """The manager makes the assistant account here: no server, no Django admin."""
    form = AssistantForm(request.POST)
    if not form.is_valid():
        _account_error(request, form)
        return redirect("accounts")
    with transaction.atomic():
        user = get_user_model().objects.create_user(
            username=form.cleaned_data["username"],
            password=form.cleaned_data["password"],
            first_name=form.cleaned_data["name"][:150],
        )
        profile = Assistant.objects.create(
            user=user, shift_start=form.cleaned_data.get("shift_start") or None
        )
        profile.groups.set(form.cleaned_data["groups"])
    classes = profile.groups.count()
    scope = f"على {classes} فصل" if classes else "على كل الفصول"
    messages.success(
        request,
        f"تم إنشاء حساب مساعد باسم {user.username} {scope}. بيدخل من التطبيق، ومش بيشوف الفلوس.",
    )
    return redirect("accounts")


@require_POST
@management_required
def assistant_toggle(request):
    profile = get_object_or_404(Assistant, pk=request.POST.get("assistant_id"))
    profile.user.is_active = not profile.user.is_active
    profile.user.save(update_fields=["is_active"])
    state = "مفتوح" if profile.user.is_active else "موقوف"
    messages.success(request, f"حساب المساعد {profile.user.username} بقى {state}")
    return redirect("accounts")
