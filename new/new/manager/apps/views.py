from pathlib import Path
import json

from django.conf import settings
from django.contrib import messages
from django.http import FileResponse
from django.http import Http404
from django.http import JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.views.decorators.http import require_safe

from center.access.guards import guarded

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


def _read_student_app(path):
    """Read the student app's own identity and version out of its assets."""
    import re as _re
    import zipfile

    with zipfile.ZipFile(path) as bundle:
        if "assets/app.js" not in bundle.namelist():
            return None
        source = bundle.read("assets/app.js").decode("utf-8", "ignore")
    if "var APP_ID = 'student';" not in source:
        return None
    code = _re.search(r"var APP_VERSION_CODE = (\d+);", source)
    name = _re.search(r"var APP_VERSION_NAME = '([^']*)';", source)
    if not code:
        return None
    return {"version_code": int(code.group(1)), "version_name": name.group(1) if name else code.group(1)}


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


@require_POST
@guarded
def student_app_publish(request):
    """Publish a new student APK from the settings page: one file, one button."""
    import hashlib
    import shutil
    import tempfile

    upload = request.FILES.get("apk")
    notes = str(request.POST.get("notes") or "").strip()[:200]
    if not upload:
        messages.error(request, "اختار ملف الـAPK الأول.")
        return redirect("settings")
    if upload.size > 120 * 1024 * 1024:
        messages.error(request, "الملف أكبر من 120 ميجا.")
        return redirect("settings")

    folder = Path(settings.STUDENT_RELEASE_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    handle, temp_path = tempfile.mkstemp(suffix=".apk")
    try:
        with open(handle, "wb") as out:
            for chunk in upload.chunks():
                out.write(chunk)
        try:
            version = _read_student_app(temp_path)
        except Exception:
            version = None
        if not version:
            messages.error(request, "الملف ده مش نسخة من تطبيق الطالب.")
            return redirect("settings")
        current = _student_release()
        if current and int(current.get("version_code") or 0) >= version["version_code"]:
            messages.error(
                request,
                "النسخة المنشورة %s أحدث أو نفس الرقم (%s)." % (current.get("version_name"), version["version_code"]),
            )
            return redirect("settings")

        digest = hashlib.sha256()
        with open(temp_path, "rb") as read_back:
            for chunk in iter(lambda: read_back.read(1024 * 256), b""):
                digest.update(chunk)
        size = Path(temp_path).stat().st_size
        shutil.move(temp_path, str(folder / "student-app.apk"))
        temp_path = ""
        info = {
            "version_code": version["version_code"],
            "version_name": version["version_name"],
            "sha256": digest.hexdigest(),
            "size": size,
            "notes": notes,
        }
        (folder / "release.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        messages.success(
            request,
            "تم نشر نسخة الطالب %s. كل موبايل هيعرف إن فيه تحديث أول ما يفتح التطبيق."
            % info["version_name"],
        )
        return redirect("settings")
    finally:
        if temp_path and Path(temp_path).exists():
            Path(temp_path).unlink()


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


@require_safe
def app_latest(request):
    from api.models.device import Device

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


def _read_app_version(path):
    """Read the version out of the APK's own assets, not from what the uploader types."""
    import re as _re
    import zipfile

    with zipfile.ZipFile(path) as bundle:
        if "AndroidManifest.xml" not in bundle.namelist():
            return None
        if "assets/app.js" not in bundle.namelist():
            return None
        source = bundle.read("assets/app.js").decode("utf-8", "ignore")
    if "var APP_ID = 'student';" in source:
        # the two apps share the build machinery; this slot is the manager's
        return None
    code = _re.search(r"var APP_VERSION_CODE = (\d+);", source)
    name = _re.search(r"var APP_VERSION_NAME = '([^']*)';", source)
    if not code:
        return None
    return {"version_code": int(code.group(1)), "version_name": name.group(1) if name else code.group(1)}


@require_POST
def app_publish(request):
    """Publish a new manager APK from the settings page, no file copying."""
    import hashlib
    import shutil
    import tempfile

    upload = request.FILES.get("apk")
    notes = str(request.POST.get("notes") or "").strip()[:200]
    if not upload:
        messages.error(request, "اختار ملف الـAPK الأول.")
        return redirect("settings")
    if upload.size > 120 * 1024 * 1024:
        messages.error(request, "الملف أكبر من 120 ميجا.")
        return redirect("settings")

    folder = Path(settings.MANAGER_RELEASE_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    handle, temp_path = tempfile.mkstemp(suffix=".apk")
    try:
        with open(handle, "wb") as out:
            for chunk in upload.chunks():
                out.write(chunk)
        try:
            version = _read_app_version(temp_path)
        except Exception:
            version = None
        if not version:
            messages.error(request, "الملف ده مش نسخة من تطبيق الإدارة.")
            return redirect("settings")
        current = _release()
        if current and int(current.get("version_code") or 0) >= version["version_code"]:
            messages.error(
                request,
                "النسخة المنشورة %s أحدث أو نفس الرقم (%s)." % (current.get("version_name"), version["version_code"]),
            )
            return redirect("settings")

        digest = hashlib.sha256()
        with open(temp_path, "rb") as read_back:
            for chunk in iter(lambda: read_back.read(1024 * 256), b""):
                digest.update(chunk)
        size = Path(temp_path).stat().st_size
        shutil.move(temp_path, str(folder / "manager-app.apk"))
        temp_path = ""
        info = {
            "version_code": version["version_code"],
            "version_name": version["version_name"],
            "sha256": digest.hexdigest(),
            "size": size,
            "notes": notes,
        }
        (folder / "release.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        messages.success(
            request,
            "تم نشر النسخة %s (%s ميجا). الموبايلات هتشوفها مع أول فتح للتطبيق."
            % (info["version_name"], round(size / (1024 * 1024), 1)),
        )
        return redirect("settings")
    finally:
        if temp_path and Path(temp_path).exists():
            Path(temp_path).unlink()
