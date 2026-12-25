"""The owner's side: requests to approve, and the list of centers."""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import connections
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST

from accounts import services as account_services
from control import services
from control.models import CenterFile, CenterRequest


def _owner(request):
    """The platform owner: a superuser of the control file, not of a center."""
    return request.user.is_authenticated and request.user.is_superuser


@csrf_exempt
@require_http_methods(["GET", "POST"])
def ask(request):
    """Anyone can ask for a center. A request writes nothing but its own row."""
    done = False
    error = ""
    if request.method == "POST":
        name = (request.POST.get("name") or "").strip()
        owner_name = (request.POST.get("owner_name") or "").strip()
        phone = (request.POST.get("phone") or "").strip()
        note = (request.POST.get("note") or "").strip()[:300]
        if not name or not owner_name or not phone:
            error = "اكتب اسم السنتر واسمك والموبايل."
        else:
            CenterRequest.objects.create(
                name=name[:120], owner_name=owner_name[:120], phone=phone[:30], note=note
            )
            done = True
    return render(request, "control/ask.html", {"done": done, "error": error})


def board(request):
    """Pending requests, the centers, and each file's size."""
    if not _owner(request):
        return redirect("/control/login/")
    pending = CenterRequest.objects.filter(state=CenterRequest.STATE_PENDING)
    centers = CenterFile.objects.all()
    return render(
        request,
        "control/board.html",
        {
            "pending": pending,
            "centers": centers,
            "total_size": sum(row.size_bytes for row in centers),
        },
    )


@require_POST
def approve(request, pk):
    if not _owner(request):
        return redirect("/control/login/")
    row = CenterRequest.objects.filter(pk=pk, state=CenterRequest.STATE_PENDING).first()
    if row is None:
        messages.error(request, "الطلب ده مش موجود أو اتحسم قبل كده.")
        return redirect("control_board")
    username = f"owner{secrets_tail()}"
    password = account_services.temporary_password()
    try:
        center = services.create_center(row, username, password, decided_by=request.user)
    except Exception as exc:  # a failed approval leaves the request pending
        messages.error(request, f"الموافقة فشلت ومفيش ملف اتساب: {exc}")
        return redirect("control_board")
    messages.success(
        request,
        f"تم إنشاء سنتر {center.name}. العنوان: /c/{center.slug}/ "
        f"وحساب المدير {username} وكلمة السر المؤقتة {password} — تتكتب مرة واحدة.",
    )
    return redirect("control_board")


@require_POST
def reject_request(request, pk):
    if not _owner(request):
        return redirect("/control/login/")
    row = CenterRequest.objects.filter(pk=pk, state=CenterRequest.STATE_PENDING).first()
    if row is None:
        messages.error(request, "الطلب ده مش موجود أو اتحسم قبل كده.")
        return redirect("control_board")
    services.reject(row, decided_by=request.user)
    messages.success(request, f"تم رفض طلب {row.name}. مفيش ملف اتcreation.")
    return redirect("control_board")


def secrets_tail():
    import secrets
    import string

    return "".join(secrets.choice(string.digits) for _ in range(4))
