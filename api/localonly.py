"""The web panel answers only on the machine that runs the server.

Phones reach the server over the LAN, so the socket is bound to every address;
this middleware is what keeps the browser pages private. Requests to the JSON API,
the playback pages and static files are allowed from anywhere (they are the app's
own surface). Everything else — every management and portal page — is refused
unless it comes from the loopback address or an address the operator listed in
SM_ADMIN_IPS.
"""
import ipaddress

from django.conf import settings
from django.http import HttpResponse

OPEN_PREFIXES = ("/api/", "/play/", "/thumb/", "/static/", "/media/", "/healthz")


def _allowed_ips():
    raw = getattr(settings, "ADMIN_ALLOWED_IPS", ("127.0.0.1", "::1"))
    if isinstance(raw, str):
        raw = [item.strip() for item in raw.split(",") if item.strip()]
    return [ipaddress.ip_address(item) for item in raw]


class LocalOnlyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path or "/"
        if path.startswith(OPEN_PREFIXES):
            return self.get_response(request)
        # A request that came through a proxy in front of the server looks local
        # from here, so it is not treated as local: the panel is opened from the
        # machine itself, not through another server.
        if not getattr(settings, "PANEL_TRUST_FORWARDED", False) and (
            request.META.get("HTTP_X_FORWARDED_FOR")
            or request.META.get("HTTP_X_REAL_IP")
        ):
            return _refused()
        remote = (request.META.get("REMOTE_ADDR") or "").strip()
        try:
            address = ipaddress.ip_address(remote)
        except ValueError:
            address = None
        if address is not None:
            if address.is_loopback or address in _allowed_ips():
                return self.get_response(request)
        return _refused()


def _refused():
    """The page a browser gets when it asks for the panel from somewhere else."""
    return HttpResponse(
        "<!doctype html><html lang=\"ar\" dir=\"rtl\"><meta charset=\"utf-8\">"
        "<title>مش متاح من الشبكة</title>"
        "<body style=\"font-family:Segoe UI,Tahoma,sans-serif;padding:40px;line-height:1.7\">"
        "<h2>لوحة الإدارة مش متاحة من الشبكة</h2>"
        "<p>الشاشات دي بتتفتح من جهاز السيرفر نفسه بس. استخدم تطبيق الأندرويد من الموبايل،"
        " أو افتح المتصفح على جهاز السيرفر.</p></body></html>",
        status=403,
        content_type="text/html; charset=utf-8",
    )
