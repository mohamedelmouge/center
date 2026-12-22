"""Who may open which portal.

The role comes from the database, never from the URL or a hidden form field:

* a Django user with ``is_staff`` is a **center manager** (the management portal);
* a user with an ``Assistant`` row is a **counter assistant**: the phone app
  only, attendance and collecting, never the money pages;
* a user linked to a ``Student`` row is **that student** (the student portal);
* any other signed-in user belongs to neither portal and is refused.

The student portal takes no student id from the URL at all: every query it runs
is filtered by ``request.user.student_profile``. That is what keeps one student
out of another student's rows, instead of a check that someone has to remember.
"""
from functools import wraps
from urllib.parse import quote

from django.contrib.auth import get_user_model
from django.shortcuts import redirect, render
from django.urls import reverse

ROLE_MANAGER = "manager"
ROLE_ASSISTANT = "assistant"
ROLE_STUDENT = "student"

NO_ROLE_MESSAGE = "الحساب ده مش مربوط بإدارة ولا بطالب. كلّم إدارة السنتر."


def student_profile(user):
    """The Student row behind this account, or None."""
    if not user or not user.is_authenticated:
        return None
    try:
        return user.student_profile
    except Exception:  # no linked row (RelatedObjectDoesNotExist)
        return None


def assistant_profile(user):
    """The Assistant row behind this account, or None."""
    if not user or not user.is_authenticated:
        return None
    try:
        return user.assistant_profile
    except Exception:  # no linked row (RelatedObjectDoesNotExist)
        return None


def role_of(user):
    if not user or not user.is_authenticated:
        return None
    if user.is_staff:
        return ROLE_MANAGER
    if assistant_profile(user) is not None:
        return ROLE_ASSISTANT
    if student_profile(user) is not None:
        return ROLE_STUDENT
    return None


def manager_count():
    """How many management accounts exist, so a fresh install can be bootstrapped."""
    return get_user_model().objects.filter(is_staff=True, is_active=True).count()


def _login_redirect(request):
    target = request.get_full_path()
    if target in ("/", ""):
        return redirect("login")
    return redirect(f"{reverse('login')}?next={quote(target)}")


def _denied(request, message):
    return render(
        request,
        "center/denied.html",
        {"message": message, "role": role_of(request.user)},
        status=403,
    )


def management_required(view):
    """Management pages: managers only. Signed-in students get a plain 403."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        role = role_of(request.user)
        if role == ROLE_MANAGER:
            return view(request, *args, **kwargs)
        if role == ROLE_ASSISTANT:
            return _denied(
                request, "حسابك حساب مساعد — بيشتغل من تطبيق إدارة السنتر على الموبايل."
            )
        if role is None and request.user.is_authenticated:
            return _denied(request, NO_ROLE_MESSAGE)
        if role is None:
            return _login_redirect(request)
        return _denied(request, "الصفحة دي بتاعة إدارة السنتر بس. حسابك حساب طالب.")

    return wrapper


def student_required(view):
    """Student pages: the signed-in student only. Managers are sent to their own portal."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        role = role_of(request.user)
        if role == ROLE_STUDENT:
            return view(request, *args, **kwargs)
        if role == ROLE_MANAGER:
            return redirect("dashboard")
        if role is None and request.user.is_authenticated:
            return _denied(request, NO_ROLE_MESSAGE)
        return _login_redirect(request)

    return wrapper
