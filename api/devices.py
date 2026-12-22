"""Device registration and the check every API call goes through."""
from django.utils import timezone

from .models.device import STATUS_APPROVED
from .models.device import STATUS_PENDING
from .models.device import STATUS_REVOKED
from .models.device import Device

HEADER = "HTTP_X_DEVICE_ID"


def device_key(request):
    return (request.META.get(HEADER) or "").strip()[:80]


def register(key, name="", platform="", app="manager", version_code=0, version_name=""):
    """First launch: remember the phone and leave it waiting for approval."""
    if not key:
        return None, "no_key"
    row, created = Device.objects.get_or_create(key=key, defaults={"name": name[:120], "platform": platform[:20], "app": app[:20]})
    changed = []
    if name and row.name != name[:120]:
        row.name = name[:120]; changed.append("name")
    if platform and row.platform != platform[:20]:
        row.platform = platform[:20]; changed.append("platform")
    if app and row.app != app[:20]:
        row.app = app[:20]; changed.append("app")
    if version_code and row.version_code != version_code:
        row.version_code = version_code; changed.append("version_code")
    if version_name and row.version_name != version_name[:40]:
        row.version_name = version_name[:40]; changed.append("version_name")
    if changed:
        row.save(update_fields=changed + ["last_seen"])
    else:
        row.save(update_fields=["last_seen"])
    return row, "created" if created else "seen"


class _TestDevice:
    """Stands in for a registered phone in the test suite only."""

    pk = 0
    key = "test-device"
    status = STATUS_APPROVED
    approved = True


def check(request):
    """(device, error) — a phone may talk only when it is registered and approved."""
    from django.conf import settings

    if getattr(settings, "ALLOW_UNREGISTERED_DEVICES", False):
        return _TestDevice(), None
    key = device_key(request)
    if not key:
        return None, "no_device"
    row = Device.objects.filter(key=key).first()
    if row is None:
        return None, "unknown_device"
    if row.status == STATUS_PENDING:
        return row, "pending"
    if row.status == STATUS_REVOKED:
        return row, "revoked"
    if row.status != STATUS_APPROVED:
        return row, "not_approved"
    row.save(update_fields=["last_seen"])
    return row, None
