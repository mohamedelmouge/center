"""The manager's device list: approve a new phone, revoke a lost one."""
from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from api.models.device import STATUS_PENDING
from api.models.device import Device
from center.access.guards import management_required


@management_required
def devices_page(request):
    rows = Device.objects.select_related("approved_by").order_by("-last_seen")[:300]
    return render(
        request,
        "manager/devices/devices.html",
        {
            "rows": rows,
            "pending": [row for row in rows if row.status == STATUS_PENDING],
            "approved": [row for row in rows if row.approved],
            "revoked": [row for row in rows if row.status == "revoked"],
        },
    )


@require_POST
@management_required
def device_approve(request):
    row = get_object_or_404(Device, pk=request.POST.get("device"))
    row.approve(request.user)
    messages.success(request, f"تم تفعيل «{row.name or row.key}».")
    return redirect("devices")


@require_POST
@management_required
def device_revoke(request):
    row = get_object_or_404(Device, pk=request.POST.get("device"))
    row.revoke()
    messages.success(request, f"تم إيقاف «{row.name or row.key}» ومسح مفاتيحه.")
    return redirect("devices")


@require_POST
@management_required
def device_target(request, device_id):
    """Mark one phone: tell it an update is waiting the next time it calls."""
    from django.utils import timezone as _tz

    row = get_object_or_404(Device, pk=device_id)
    row.update_asked_at = _tz.now()
    row.save(update_fields=["update_asked_at", "last_seen"])
    messages.success(request, "هيتقاله إن فيه تحديث أول ما يتصل.")
    return redirect("devices")
