from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

@require_POST
def device_target(request, device_id):
    """Mark one phone: tell it an update is waiting the next time it calls."""
    from django.utils import timezone as _tz

    from api.models.device import Device

    row = get_object_or_404(Device, pk=device_id)
    row.update_asked_at = _tz.now()
    row.save(update_fields=["update_asked_at", "last_seen"])
    messages.success(request, "هيتقاله إن فيه تحديث أول ما يتصل.")
    return redirect("settings")
