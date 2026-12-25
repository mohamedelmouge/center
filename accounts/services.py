"""The door: who came in, who was refused, and what an account may do."""
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.utils import timezone

from accounts.models import LoginEvent
from center.access import roles as access


def role_number(role):
    """The stored number for a role name (or unknown when there is none)."""
    return {
        access.ROLE_MANAGER: LoginEvent.ROLE_MANAGER,
        access.ROLE_ASSISTANT: LoginEvent.ROLE_ASSISTANT,
        access.ROLE_STUDENT: LoginEvent.ROLE_STUDENT,
        access.ROLE_PARENT: LoginEvent.ROLE_PARENT,
        access.ROLE_TEACHER: LoginEvent.ROLE_TEACHER,
    }.get(role, LoginEvent.ROLE_UNKNOWN)


def record(handle, result, user=None, role=None, reason="", request=None):
    """Write one attempt. Never raises: the log must not break a sign-in."""
    try:
        LoginEvent.objects.create(
            user=user if getattr(user, "pk", None) else None,
            handle=str(handle or "")[:120],
            role=role_number(role if role is not None else access.role_of(user)),
            result=result,
            reason=str(reason or "")[:40],
            ip=(request.META.get("REMOTE_ADDR") or "")[:45] if request is not None else "",
            device=(request.META.get("HTTP_USER_AGENT") or "")[:120] if request is not None else "",
        )
    except Exception:  # pragma: no cover - a log line must never stop a login
        pass


def record_ok(handle, user, request=None):
    record(handle, LoginEvent.RESULT_OK, user=user, request=request)


def record_failed(handle, request=None, reason="bad_credentials"):
    record(handle, LoginEvent.RESULT_FAILED, request=request, reason=reason)


def recent(limit=200):
    return LoginEvent.objects.select_related("user").all()[:limit]


def refused_for(handle, since_minutes=15):
    """How many times this handle was refused recently, for the panel to show."""
    since = timezone.now() - timezone.timedelta(minutes=since_minutes)
    return LoginEvent.objects.filter(
        handle=str(handle or "")[:120], result=LoginEvent.RESULT_FAILED, at__gte=since
    ).count()


PERMISSIONS = {
    access.ROLE_MANAGER: [
        "students", "groups", "attendance", "payments", "money", "reports",
        "exams", "videos", "devices", "printing", "accounts", "settings",
    ],
    access.ROLE_ASSISTANT: [
        "students.read", "groups.read", "attendance.write", "payments.collect",
        "notices.read", "shift.write",
    ],
    access.ROLE_STUDENT: [
        "own.home", "own.attendance", "own.grades", "own.payments", "own.card",
        "own.videos", "own.exams",
    ],
    access.ROLE_PARENT: [
        "children.read", "children.attendance", "children.grades",
        "children.payments", "children.comments", "children.videos",
    ],
}


def permissions_for(user):
    """What this account may do, as the app shows it on his own screen."""
    return PERMISSIONS.get(access.role_of(user), [])


def logout_everywhere(user):
    """End every session this account has: every phone and every browser.

    Phones are rows in ApiToken; browsers are Django sessions, which have to be
    read one by one because the account is inside the session data.
    """
    from api.models.token import ApiToken

    tokens = ApiToken.objects.filter(user=user).delete()[0]
    sessions = 0
    for session in Session.objects.filter(expire_date__gte=timezone.now()):
        try:
            data = session.get_decoded()
        except Exception:
            continue
        if str(data.get("_auth_user_id")) == str(user.pk):
            session.delete()
            sessions += 1
    return {"tokens": tokens, "sessions": sessions}


# --- passwords -------------------------------------------------------------

TEMP_WORDS = (
    "نجم", "قمر", "بحر", "نور", "وردة", "شمس", "جبل", "نهر", "سحاب", "قلم",
)


def temporary_password():
    """A password the manager can read out loud once: two words and four digits."""
    import secrets

    words = "".join(secrets.choice(TEMP_WORDS) for _ in range(2))
    return f"{words}{secrets.randbelow(9000) + 1000}"


def state_of(user):
    from accounts.models import PasswordState

    row, _created = PasswordState.objects.get_or_create(user=user)
    return row


def needs_change(user):
    """Whether this account is still carrying a password someone else chose."""
    from accounts.models import PasswordState

    row = PasswordState.objects.filter(user=user).first()
    return bool(row and row.must_change)


def set_password(user, raw, must_change=False, given_by=None):
    """Set a password the Django way and remember whether it has to change."""
    user.set_password(raw)
    user.save(update_fields=["password"])
    row = state_of(user)
    row.must_change = must_change
    row.changed_at = timezone.now()
    if must_change:
        row.given_by = given_by
        row.given_at = timezone.now()
    else:
        row.given_by = None
        row.given_at = None
    row.save()
    return row


def reset_password(user, given_by=None):
    """A manager-driven reset: one temporary password, handed over by hand.

    There is no mail server on a center's network, so the password is generated
    here, shown to the manager once, and never kept in clear anywhere.
    """
    raw = temporary_password()
    set_password(user, raw, must_change=True, given_by=given_by)
    # whoever was signed in with the old password is signed out at the same moment
    logout_everywhere(user)
    return raw


def password_problems(raw, user=None):
    """The same rules Django's validators apply, as a list of Arabic messages."""
    from django.contrib.auth.password_validation import validate_password
    from django.core.exceptions import ValidationError

    try:
        validate_password(raw, user=user)
    except ValidationError as exc:
        return list(exc.messages)
    return []
