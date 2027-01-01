from django.contrib import messages
from django.contrib.auth import authenticate
from django.contrib.auth import get_user_model
from django.contrib.auth import login
from django.contrib.auth import logout
from django.core.cache import cache
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from accounts import services as account_services
from center.access.roles import ROLE_MANAGER
from center.access.roles import ROLE_PARENT
from center.access.roles import ROLE_STUDENT
from center.access.roles import ROLE_TEACHER
from center.access.roles import role_of
from center.auth.forms import LoginForm
from center.auth.forms import ManagerSetupForm
from center.auth.limits import FAIL_LIMIT
from center.auth.limits import FAIL_WINDOW
from center.models.center import Center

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
    if role == ROLE_MANAGER:
        return "dashboard"
    if role == ROLE_TEACHER:
        return "teacher_home"
    if role == ROLE_STUDENT:
        return "student_home"
    if role == ROLE_PARENT:
        return "parent_home"
    # an assistant works from the manager app, and an account that is not linked
    # yet has only its own page: both land there
    return "self_account"


def _any_manager_exists():
    return get_user_model().objects.filter(is_staff=True).exists()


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
                    account_services.record_failed(username, request)
                    error = "اسم المستخدم أو كلمة المرور غلط."
            elif not user.is_active:
                error = "الحساب موقوف. كلّم إدارة السنتر."
            else:
                role = role_of(user)
                cache.delete(key)
                account_services.record_ok(username, user, request)
                login(request, user)
                target = _safe_next(request)
                if role is not None and target and (
                    (role == ROLE_MANAGER and target.startswith("/manage/"))
                    or (role == ROLE_STUDENT and target.startswith("/student/"))
                    or (role == ROLE_TEACHER and target.startswith("/teacher/"))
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


def setup_view(request):
    """Create the first manager. Closed for good as soon as one exists."""
    if _any_manager_exists():
        messages.info(request, "في حساب إدارة بالفعل. سجّل الدخول بيه.")
        return redirect("login")

    form = ManagerSetupForm(request.POST or None)
    if request.method == "POST":
        if form.is_valid():
            from django.db import transaction

            with transaction.atomic():
                # Asked again inside the transaction: two setup pages submitted
                # at the same moment on a brand-new install both passed the check
                # above and both made a manager.
                if _any_manager_exists():
                    messages.info(request, "في حساب إدارة بالفعل. سجّل الدخول بيه.")
                    return redirect("login")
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
