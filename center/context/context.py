from center import services
from center.access.roles import ROLE_MANAGER
from center.access.roles import ROLE_STUDENT
from center.access.roles import role_of
from center.access.roles import student_profile
from center.context.active import _mark_active
from center.context.nav import manager_nav_items
from center.context.nav import student_nav_items
from center.theme import logo as theme_logo
from center.theme import palette as theme_palette
from center.models.center import Center

def center_context(request):
    try:
        center = Center.get()
    except Exception:
        center = None
    role = role_of(getattr(request, "user", None))
    if role == ROLE_STUDENT:
        items = _mark_active(student_nav_items(request), getattr(request, "path", ""))
    elif role == ROLE_MANAGER:
        items = _mark_active(manager_nav_items(request), getattr(request, "path", ""))
    else:
        items = []
    profile = student_profile(getattr(request, "user", None))
    if role == ROLE_STUDENT and profile is not None:
        account_name = profile.name
        account_role_label = f"طالب · كود {profile.code}"
        account_initial = profile.initial()
    elif role == ROLE_MANAGER:
        user = request.user
        account_name = (user.get_full_name() or "").strip() or user.username
        account_role_label = "إدارة السنتر"
        account_initial = account_name.strip()[:1]
    else:
        account_name = ""
        account_role_label = ""
        account_initial = ""
    day = services.today()
    chosen = theme_palette.for_center(center) if center is not None else None
    return {
        "center": center,
        "theme_css": theme_palette.css_text(chosen) if chosen is not None else "",
        "palette": chosen.as_dict() if chosen is not None else {},
        "logo": theme_logo.urls(center) if center is not None else None,
        "nav_items": items,
        "role": role,
        "account_name": account_name,
        "account_role_label": account_role_label,
        "account_initial": account_initial,
        "today": day,
        "today_label": f"{services.weekday_label(services.js_weekday(day))} {services.date_label(day)}".strip(),
        "current_month": services.month_key(day),
        "current_month_label": services.month_label(day),
    }
