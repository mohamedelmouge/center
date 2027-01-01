from functools import wraps
from urllib.parse import quote
from urllib.parse import urlsplit
import logging

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse

from center.access.roles import NO_ROLE_MESSAGE
from center.access.roles import ROLE_ASSISTANT
from center.access.roles import ROLE_MANAGER
from center.access.roles import ROLE_TEACHER
from center.access.roles import role_of
from center.access.roles import student_profile
from center.access.roles import teacher_profile

logger = logging.getLogger(__name__)

def back_to(request):
    """Where a failed form goes back to: its own page, and only this server's.

    The Referer is a header the browser sends, and a page the center did not
    write chooses it. A same-server page is followed; anything else - another
    host, a scheme, a protocol-relative address - falls back to the dashboard
    rather than carrying a manager to someone else's site after an error.
    """
    referer = (request.META.get("HTTP_REFERER") or "").strip()
    if referer:
        try:
            parts = urlsplit(referer)
            host = request.get_host()
        except Exception:  # a malformed header, or a host this server refuses
            parts = None
            host = ""
        if parts is not None:
            path_only = referer.startswith("/") and not referer.startswith("//")
            if path_only and not parts.scheme and not parts.netloc:
                return referer
            if parts.scheme in ("http", "https") and parts.netloc == host:
                return f"{parts.path or '/'}" + (f"?{parts.query}" if parts.query else "")
    return reverse("dashboard")


def guarded(view):
    """Turn an unexpected failure into a visible error instead of a broken page."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        try:
            return view(request, *args, **kwargs)
        except Http404:
            raise
        except PermissionDenied:
            # a refusal is answered as one. Turning it into a redirect would hide
            # the refusal behind a friendly message and land the visitor on a page
            # they never asked for.
            raise
        except Exception:
            logger.exception("view %s failed", view.__name__)
            messages.error(request, "حصل خطأ غير متوقع أثناء تنفيذ العملية. راجع سجل التشغيل وحاول تاني.")
            return redirect(back_to(request))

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
    """Student pages: the account with a student row. Managers go to their own portal.

    The row decides, not the single role name: one account can be more than one
    thing - a student who is also a parent, a teacher with a child in the center
    - and asking ``role_of`` for one answer sent such an account round the login
    page instead of into the portal it holds.
    """

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if student_profile(request.user) is not None:
            return view(request, *args, **kwargs)
        role = role_of(request.user)
        if role == ROLE_MANAGER:
            return redirect("dashboard")
        if role == ROLE_TEACHER:
            return redirect("teacher_home")
        if role is None and request.user.is_authenticated:
            return _denied(request, NO_ROLE_MESSAGE)
        if role is None:
            return _login_redirect(request)
        return _denied(request, "الصفحة دي بتاعة الطلبة بس. حسابك مش حساب طالب.")

    return wrapper


def teacher_required(view):
    """Teacher pages: the account with a teacher row (see ``student_required``)."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if teacher_profile(request.user) is not None:
            return view(request, *args, **kwargs)
        role = role_of(request.user)
        if role == ROLE_MANAGER:
            return redirect("dashboard")
        if student_profile(request.user) is not None:
            return redirect("student_home")
        if role is None and request.user.is_authenticated:
            return _denied(request, NO_ROLE_MESSAGE)
        if role is None:
            return _login_redirect(request)
        return _denied(request, "الصفحة دي بتاعة المدرسين بس. حسابك مش حساب مدرس.")

    return wrapper
