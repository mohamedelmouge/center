"""Parent linking from the manager app."""
from django.contrib.auth import get_user_model
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from manager.app.base import _body
from manager.app.base import api_manager
from parent import services as parent_services
from parent.models import ParentLink
from parent.models import ParentProfile


@require_safe
@api_manager
def parents(request):
    rows = ParentLink.objects.select_related("parent__user", "student").order_by("student__name")[:300]
    accounts = ParentProfile.objects.select_related("user").order_by("id")[:200]
    return _json(
        {
            "links": [
                {
                    "id": row.pk,
                    "student_id": row.student_id,
                    "student": row.student.name,
                    "code": row.student.code,
                    "parent_id": row.parent_id,
                    "parent": row.parent.user.get_full_name() or row.parent.user.username,
                    "phone": row.parent.phone,
                    "relation": row.relation,
                }
                for row in rows
            ],
            "accounts": [
                {"id": row.pk, "phone": row.phone, "name": row.user.get_full_name() or row.user.username}
                for row in accounts
            ],
        }
    )


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def parent_link(request):
    body = _body(request) or {}
    student = parent_services.find_student(body.get("student"))
    if student is None:
        return _error("مفيش طالب بالكود أو الموبايل ده.", 404, "no_student")
    phone = str(body.get("phone") or "").strip()
    profile = parent_services.parent_for_phone(phone) if phone else None
    if profile is None:
        return _error("مفيش حساب ولي أمر بالموبايل ده. اعمل الحساب الأول.", 404, "no_parent")
    row = parent_services.link(profile, student, str(body.get("relation") or ""))
    return _json({"link": {"id": row.pk, "student": student.name, "parent": profile.phone}})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def parent_unlink(request):
    body = _body(request) or {}
    deleted, _detail = ParentLink.objects.filter(pk=body.get("id")).delete()
    if not deleted:
        return _error("الرابط مش موجود.", 404, "not_found")
    return _json({"deleted": deleted})


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def parent_account(request):
    body = _body(request) or {}
    phone = str(body.get("phone") or "").strip()
    password = str(body.get("password") or "")
    name = str(body.get("name") or "").strip()
    if not phone or not password:
        return _error("اكتب الموبايل وكلمة السر.", 400, "missing")
    if len(password) < 8:
        return _error("كلمة السر 8 حروف على الأقل.", 400, "weak_password")
    if ParentProfile.objects.filter(phone=phone).exists() or get_user_model().objects.filter(username=phone).exists():
        return _error("الموبايل ده مستعمل بالفعل.", 400, "taken")
    user = get_user_model().objects.create_user(username=phone, password=password, first_name=name[:150])
    profile = ParentProfile.objects.create(user=user, phone=phone)
    return _json({"account": {"id": profile.pk, "phone": phone, "name": name}})
