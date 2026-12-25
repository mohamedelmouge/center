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
            return self.get_response(request)
        finally:
            current.clear()
