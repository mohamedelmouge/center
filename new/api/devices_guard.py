"""The one gate every API view passes: a registered, approved, unrevoked device."""
from api.json import error as _error

from . import devices as device_rules

MESSAGES = {
    "no_device": ("الجهاز مش مسجل. افتح التطبيق تاني.", "no_device"),
    "unknown_device": ("الجهاز مش مسجل على السيرفر. اطلب من الإدارة الموافقة عليه.", "unknown_device"),
    "pending": ("الجهاز مستني موافقة إدارة السنتر. كلّم المدير يفعّله.", "device_pending"),
    "revoked": ("الجهاز ده متوقف. كلّم إدارة السنتر.", "device_revoked"),
    "not_approved": ("الجهاز مش مفعّل. كلّم إدارة السنتر.", "device_not_approved"),
}


def guard(request):
    """(device, None) when the caller is a phone we know, else (None, error response)."""
    device, problem = device_rules.check(request)
    if problem is None:
        return device, None
    message, code = MESSAGES.get(problem, ("الجهاز مش مسموح.", "device_blocked"))
    return None, _error(message, 403, code)
