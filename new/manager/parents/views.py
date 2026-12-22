"""The center links a student to a parent: by phone number or by student code."""
from django.contrib import messages
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center.access.guards import management_required
from center.auth.limits import FAIL_LIMIT  # noqa: F401  (kept for parity of imports)
from parent import services as parent_services
from parent.models import ParentLink
from parent.models import ParentProfile
from student.models.student import Student


@management_required
def parents_page(request):
    links = (
        ParentLink.objects.select_related("parent__user", "student")
        .order_by("student__name")[:300]
    )
    return render(
        request,
        "manager/parents/parents.html",
        {
            "links": links,
            "students": Student.objects.filter(active=True).order_by("name")[:500],
            "accounts": ParentProfile.objects.select_related("user").order_by("id")[:200],
        },
    )


@require_POST
@management_required
def parent_link(request):
    text = (request.POST.get("student") or "").strip()
    phone = (request.POST.get("phone") or "").strip()
    relation = (request.POST.get("relation") or "").strip()
    student = parent_services.find_student(text)
    if student is None:
        messages.error(request, "مفيش طالب بالكود أو الموبايل ده.")
        return redirect("parents")
    if not phone:
        messages.error(request, "اكتب موبايل ولي الأمر.")
        return redirect("parents")
    profile = parent_services.parent_for_phone(phone)
    if profile is None:
        messages.error(request, f"مفيش حساب ولي أمر بالموبايل {phone}. اعمل الحساب الأول من شاشة الحسابات.")
        return redirect("parents")
    parent_services.link(profile, student, relation)
    messages.success(request, f"تم ربط {student.name} بـ {profile}.")
    return redirect("parents")


@require_POST
@management_required
def parent_unlink(request):
    link_id = request.POST.get("link") or ""
    row = ParentLink.objects.filter(pk=link_id).first()
    if row is None:
        messages.error(request, "الرابط مش موجود.")
        return redirect("parents")
    name = row.student.name
    row.delete()
    messages.success(request, f"تم فصل {name}.")
    return redirect("parents")


@require_POST
@management_required
def parent_account_create(request):
    """A parent login: username is the phone, so the parent signs in with it."""
    from django.contrib.auth import get_user_model

    phone = (request.POST.get("phone") or "").strip()
    password = (request.POST.get("password") or "").strip()
    name = (request.POST.get("name") or "").strip()
    if not phone or not password:
        messages.error(request, "اكتب الموبايل وكلمة السر.")
        return redirect("parents")
    if len(password) < 8:
        messages.error(request, "كلمة السر 8 حروف على الأقل.")
        return redirect("parents")
    if ParentProfile.objects.filter(phone=phone).exists() or get_user_model().objects.filter(username=phone).exists():
        messages.error(request, "الموبايل ده مستعمل بالفعل.")
        return redirect("parents")
    user = get_user_model().objects.create_user(username=phone, password=password, first_name=name[:150])
    ParentProfile.objects.create(user=user, phone=phone)
    messages.success(request, f"تم عمل حساب ولي أمر للموبايل {phone}.")
    return redirect("parents")
