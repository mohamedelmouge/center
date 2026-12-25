from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth import update_session_auth_hash
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center.access.guards import guarded

from assistant.forms import AssistantForm
from center.access.guards import management_required
from center.models.center import Center
from assistant.models.assistant import Assistant
from student.models.student import Student
from student.account.forms import StudentAccountForm
from student.account.forms import StudentPasswordForm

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
        from center.demo import DEMO_PASSWORD

        demo_password = DEMO_PASSWORD
    return render(
        request,
        "manager/accounts/accounts.html",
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
                    "groups": profile.groups.order_by("subject__name"),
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


def login_log(request):
    """Every sign-in attempt, the good ones and the refused ones."""
    from accounts import services as account_services

    rows = list(account_services.recent(300))
    return render(
        request,
        "manager/accounts/login_log.html",
        {
            "rows": rows,
            "refused": sum(1 for row in rows if not row.ok),
        },
    )


@require_POST
@guarded
def logout_everywhere(request):
    """End every session this account has, on every phone and browser."""
    from accounts import services as account_services

    counts = account_services.logout_everywhere(request.user)
    messages.success(
        request,
        f"تم إنهاء كل الجلسات: {counts['tokens']} مفتاح تطبيق و{counts['sessions']} جلسة متصفح.",
    )
    return redirect("accounts")


@require_POST
@management_required
def account_reset(request):
    """Give this account a temporary password, shown to the manager once.

    There is no mail server on a center's network: the manager reads it out and
    hands it over, and the account has to choose its own at the next sign-in.
    """
    from accounts import services as account_services

    user_id = request.POST.get("user_id")
    user = get_user_model().objects.filter(pk=user_id).first()
    if user is None:
        messages.error(request, "الحساب مش موجود.")
        return redirect("accounts")
    raw = account_services.reset_password(user, given_by=request.user)
    messages.success(
        request,
        f"كلمة سر مؤقتة لـ {user.get_full_name() or user.username}: {raw} "
        "— اكتبها له مرة واحدة، وهيتطلب يغيّرها أول دخول.",
    )
    return redirect("accounts")


def my_password(request):
    """The manager's own password, changed from inside the program."""
    from accounts import services as account_services

    error = ""
    done = False
    if request.method == "POST":
        current = request.POST.get("current") or ""
        new = request.POST.get("new") or ""
        again = request.POST.get("again") or ""
        if not request.user.check_password(current):
            error = "كلمة السر الحالية غلط."
        elif new != again:
            error = "الجديد مش متطابق."
        else:
            problems = account_services.password_problems(new, request.user)
            if problems:
                error = " ".join(problems)
            else:
                account_services.set_password(request.user, new)
                update_session_auth_hash(request, request.user)
                done = True
    return render(
        request,
        "manager/accounts/my_password.html",
        {"error": error, "done": done},
    )
