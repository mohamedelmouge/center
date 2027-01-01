"""The center is named in the path: /c/<slug>/rest-of-the-url."""
from django.http import Http404

from control import current, services
from control.models import CenterFile

PREFIX = "/c/"


def split_center(path):
    """('/c/nour/manage/', 'nour', '/manage/') - or (path, '', path)."""
    if not path.startswith(PREFIX):
        return path, "", path
    rest = path[len(PREFIX):]
    slug, _, tail = rest.partition("/")
    if not slug:
        return path, "", path
    return path, slug, "/" + tail


# Paths that are the same for every center: a redirect to one of them is left
# exactly as it is.
SHARED_PREFIXES = ("/c/", "/api/", "/media/", "/static/", "/play/", "/thumb/", "/healthz")


def _keep_inside(response, slug):
    """A redirect out of a center's page goes back into the same center.

    Without this, a form that answers ``redirect("students")`` sends the browser
    to ``/students/`` - outside the center - and the next request is served by
    the default database instead of this center's.
    """
    location = response.get("Location") if hasattr(response, "get") else None
    if not location or not location.startswith("/"):
        return response
    if location.startswith(SHARED_PREFIXES):
        return response
    response["Location"] = f"/c/{slug}{location}"
    return response


# The hub's own pages, and the surfaces that are the same for every center: a
# request to one of these does not need a center in its path.
HUB_PATHS = ("/control/", "/request/", "/c/")


def _refuse_a_bare_panel_path(request):
    """On a hub, a panel page without a center in its path is refused.

    ``/manage/`` with no ``/c/<slug>/`` in front is served by the server's own
    default database, which on a hub is not a center at all - but a page opened
    there looks like the panel and can be set up as one. When at least one
    center is registered, the bare panel addresses answer 404 and the center's
    own address is the only way in. A single-center install has no registered
    centers, so nothing changes there.
    """
    path = request.path_info or "/"
    if path.startswith(SHARED_PREFIXES) or path.startswith(HUB_PATHS):
        return
    try:
        from control.models import CenterFile

        if not CenterFile.objects.exists():
            return
    except Exception:  # no control file (a plain single-center install)
        return
    raise Http404("مش موجود")


class CenterMiddleware:
    """Mounts the request on the center its path names, and on nothing else.

    An unknown slug, a rejected request and a typo all answer the same 404, so
    the address cannot be used to find out which centers exist.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        original, slug, rest = split_center(request.path_info)
        if not slug:
            _refuse_a_bare_panel_path(request)
            return self.get_response(request)
        row = CenterFile.objects.filter(slug=slug).first()
        if row is None:
            raise Http404("مش موجود")
        alias = services.alias_for(row.slug)
        services._register(alias, row.path)
        current.set_alias(alias)
        request.center = row
        request.path_info = rest
        try:
            response = self.get_response(request)
        finally:
            current.clear()
        return _keep_inside(response, slug)
