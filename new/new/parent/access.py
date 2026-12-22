"""The parent's guard: a signed-in account with a ParentProfile."""
from functools import wraps
from urllib.parse import quote

from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse

from center.access.roles import ROLE_PARENT
from center.access.roles import role_of


def parent_profile(user):
    if not user or not user.is_authenticated:
        return None
    try:
        return user.parent_profile
    except Exception:
        return None


def parent_required(view):
    """Only a parent account reaches these pages; everyone else is turned away."""

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        profile = parent_profile(request.user)
        if profile is None:
            if not request.user.is_authenticated:
                target = request.get_full_path()
                return redirect(f"{reverse('login')}?next={quote(target)}")
            return render(
                request,
                "center/denied.html",
                {"message": "الحساب ده مش حساب ولي أمر. كلّم إدارة السنتر.", "role": role_of(request.user)},
                status=403,
            )
        request.parent_profile = profile
        return view(request, *args, **kwargs)

    return wrapper
