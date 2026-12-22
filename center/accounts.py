"""Sign-in, first-run setup, and the management of student logins.

Nothing here decides what a person may see: that is ``center.access``. These
views only create and check the accounts those roles read from the database.
"""
import logging

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.core.cache import cache
from django.shortcuts import  redirect, render
from django.views.decorators.http import require_POST

from .access import (
    NO_ROLE_MESSAGE,
    ROLE_MANAGER,
    ROLE_STUDENT,
    role_of,
)
from .forms import LoginForm, ManagerSetupForm
from .models import Center

logger = logging.getLogger(__name__)

# A short in-process brake on password guessing. LocMem cache is per process,
# so a multi-worker deployment should point CACHES at something shared.
FAIL_LIMIT = 8
FAIL_WINDOW = 15 * 60

# needes
def _landing_for(role):
    return "dashboard" if role == ROLE_MANAGER else "student_home"

def _any_manager_exists():
    return get_user_model().objects.filter(is_staff=True).exists()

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


#views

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

