"""Views. Every page reads its numbers from the database through center.services."""
import json
from pathlib import Path

from django.contrib.auth import get_user_model
from django.conf import settings
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_safe

from .access import ROLE_MANAGER, ROLE_STUDENT, role_of

# needs

def _student_release():
    """The newest student APK on this server, or None when nothing is published."""
    folder = Path(settings.STUDENT_RELEASE_DIR)
    info = folder / "release.json"
    apk = folder / "student-app.apk"
    if not info.exists() or not apk.exists():
        return None
    try:
        data = json.loads(info.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    data["path"] = str(apk)
    data["size"] = apk.stat().st_size
    return data

def _release():
    """The newest manager APK on this server, or None when nothing is published."""
    folder = Path(settings.MANAGER_RELEASE_DIR)
    info = folder / "release.json"
    apk = folder / "manager-app.apk"
    if not info.exists() or not apk.exists():
        return None
    try:
        data = json.loads(info.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    data["path"] = str(apk)
    data["size"] = apk.stat().st_size
    return data



# views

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


@require_safe
def student_app_latest(request):
    """What the newest student app is, for a phone that asks before signing in."""
    data = _student_release()
    if not data:
        return JsonResponse({"published": False})
    return JsonResponse(
        {
            "published": True,
            "version_code": int(data.get("version_code") or 0),
            "version_name": str(data.get("version_name") or ""),
            "sha256": str(data.get("sha256") or ""),
            "size": data["size"],
            "notes": str(data.get("notes") or ""),
            "url": request.build_absolute_uri(reverse("student_app_download")),
        }
    )


@require_safe
def student_app_download(request):
    data = _student_release()
    if not data:
        raise Http404("مفيش نسخة من تطبيق الطالب منشورة على السيرفر")
    response = FileResponse(
        open(data["path"], "rb"), content_type="application/vnd.android.package-archive"
    )
    response["Content-Disposition"] = 'attachment; filename="student-app-%s.apk"' % (
        data.get("version_name") or "latest"
    )
    return response


@require_safe
def app_latest(request):
    from .models import Device

    data = _release()
    if not data:
        return JsonResponse({"published": False})
    targeted = False
    key = str(request.GET.get("device") or "").strip()[:80]
    if key:
        row = Device.objects.filter(key=key).first()
        targeted = bool(row and row.update_asked_at)
    return JsonResponse(
        {
            "published": True,
            "version_code": int(data.get("version_code") or 0),
            "version_name": str(data.get("version_name") or ""),
            "sha256": str(data.get("sha256") or ""),
            "size": data["size"],
            "notes": str(data.get("notes") or ""),
            "targeted": targeted,
            "url": request.build_absolute_uri(reverse("app_download")),
        }
    )

@require_safe
def app_download(request):
    data = _release()
    if not data:
        raise Http404("مفيش نسخة منشورة على السيرفر")
    response = FileResponse(open(data["path"], "rb"), content_type="application/vnd.android.package-archive")
    response["Content-Disposition"] = 'attachment; filename="manager-app-%s.apk"' % (data.get("version_name") or "latest")
    return response
