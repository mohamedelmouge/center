from django.contrib.auth import get_user_model
from django.shortcuts import redirect

from center.access.roles import ROLE_MANAGER
from center.access.roles import ROLE_STUDENT
from center.access.roles import role_of

def home(request):
    """Send each visitor to the portal their account belongs to."""
    role = role_of(request.user)
    if role == ROLE_MANAGER:
        return redirect("dashboard")
    if role == ROLE_STUDENT:
        return redirect("student_home")
    if not get_user_model().objects.filter(is_staff=True).exists():
        return redirect("setup")
    return redirect("login")


def _form_errors(form):
    parts = []
    for field, errors in form.errors.items():
        label = form.fields[field].label if field in form.fields else field
        parts.append(f"{label}: {' '.join(errors)}")
    return " | ".join(parts) or "راجع البيانات المدخلة"
