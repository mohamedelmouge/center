from functools import wraps
from urllib.parse import quote
import logging

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse

from center.access.roles import NO_ROLE_MESSAGE
from center.access.roles import ROLE_ASSISTANT
from center.access.roles import ROLE_MANAGER
from center.access.roles import ROLE_STUDENT
from center.access.roles import ROLE_TEACHER
from center.access.roles import role_of

logger = logging.getLogger(__name__)

def guarded(view):
    """Turn an unexpected failure into a visible error instead of a broken page."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except Http404:
            raise
        except Exception:
            logger.exception("view %s failed", view.__name__)
            messages.error(request, "حصل خطأ غير متوقع أثناء تنفيذ العملية. راجع سجل التشغيل وحاول تاني.")
            target = request.META.get("HTTP_REFERER") or reverse("dashboard")
            return redirect(target)

    return wrapper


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


def teacher_required(view):
    """Teacher pages: the signed-in teacher only."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        role = role_of(request.user)
        if role == ROLE_TEACHER:
            return view(request, *args, **kwargs)
        if role == ROLE_MANAGER:
            return redirect("dashboard")
        if role == ROLE_STUDENT:
            return redirect("student_home")
        if role is None and request.user.is_authenticated:
            return _denied(request, NO_ROLE_MESSAGE)
        return _login_redirect(request)

    return wrapper
