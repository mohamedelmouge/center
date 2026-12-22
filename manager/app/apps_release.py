"""Publishing the two APKs from the manager app."""
import json
import re
import zipfile
from pathlib import Path

from django.conf import settings
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_safe

from api.json import error as _error
from api.json import json_response as _json
from manager.app.base import api_manager

MANAGER = "manager"
STUDENT = "student"


def _folder(which):
    return Path(settings.MANAGER_RELEASE_DIR if which == MANAGER else settings.STUDENT_RELEASE_DIR)


def _read_release(which):
    folder = _folder(which)
    info = folder / "release.json"
    apk = folder / ("manager-app.apk" if which == MANAGER else "student-app.apk")
    if not info.exists() or not apk.exists():
        return None
    try:
        data = json.loads(info.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    data["size"] = apk.stat().st_size
    return data


def _version_of(path, which):
    """Read the version out of the APK's own assets, never from the file name."""
    asset = "assets/app.js"
    with zipfile.ZipFile(path) as bundle:
        if asset not in bundle.namelist():
            return None
        source = bundle.read(asset).decode("utf-8", "ignore")
    if which == STUDENT and "var APP_ID = 'student';" not in source:
        return None
    code = re.search(r"var APP_VERSION_CODE = (\d+);", source)
    name = re.search(r"var APP_VERSION_NAME = '([^']*)';", source)
    if not code:
        return None
    return {"version_code": int(code.group(1)), "version_name": name.group(1) if name else code.group(1)}


@require_safe
@api_manager
def releases(request):
    payload = {}
    for which in (MANAGER, STUDENT):
        data = _read_release(which)
        payload[which] = (
            {
                "published": True,
                "version_code": int(data.get("version_code") or 0),
                "version_name": str(data.get("version_name") or ""),
                "size": data.get("size", 0),
            }
            if data
            else {"published": False}
        )
    return _json(payload)


@csrf_exempt
@require_http_methods(["POST"])
@api_manager
def publish(request):
    """Upload an APK. The version is read from inside the file."""
    which = (request.POST.get("app") or MANAGER).strip()
    if which not in (MANAGER, STUDENT):
        return _error("نوع التطبيق غير معروف.", 400, "bad_app")
    upload = request.FILES.get("file")
    if upload is None:
        return _error("اختار ملف APK.", 400, "missing_file")
    folder = _folder(which)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / ("manager-app.apk" if which == MANAGER else "student-app.apk")
    with open(target, "wb") as handle:
        for chunk in upload.chunks():
            handle.write(chunk)
    try:
        version = _version_of(target, which)
    except (zipfile.BadZipFile, OSError):
        target.unlink(missing_ok=True)
        return _error("الملف مش APK سليم.", 400, "bad_apk")
    if version is None:
        target.unlink(missing_ok=True)
        return _error("مش لاقي رقم النسخة جوه الملف.", 400, "no_version")
    (folder / "release.json").write_text(json.dumps(version), encoding="utf-8")
    return _json({"published": True, "app": which, **version, "size": target.stat().st_size})
