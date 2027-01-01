"""Handing the stylesheets and the uploads back when the program is the web server.

`run_windows.bat` and `run_lan_windows.bat` start Django itself. The network one
runs with DEBUG off, and that is also when Django stops answering for the files
under STATIC_URL: the pages still arrive, but without their stylesheet, so the
panel shows as raw HTML in the browser.

These two routes are the smallest honest fix. The lookup is Django's own - the
same finders `runserver` uses - so a file is served by the name the template
already names it. Both lookups normalize the path and refuse to leave their
root, so neither route can hand back a file beside the program.

In production the front server owns both folders and `SERVE_STATIC_FILES` is
off: these routes then answer 404 rather than compete with it.
"""
import re

from django.conf import settings
from django.contrib.staticfiles import views as static_views
from django.http import Http404
from django.urls import re_path
from django.views.static import serve as serve_from_folder


def _refuse_when_the_front_server_owns_the_files():
    if not getattr(settings, "SERVE_STATIC_FILES", False):
        raise Http404("الملفات دي بيخدمها السيرفر اللي قدام البرنامج.")


def static_file(request, path):
    """One stylesheet, script or image, from the static folders."""
    _refuse_when_the_front_server_owns_the_files()
    return static_views.serve(request, path, insecure=True)


def _current_folder():
    """The folder this request's center writes its files into."""
    from control import current

    return current.get_alias() or "local"


def uploaded_file(request, path):
    """A file the center uploaded - behind the right login.

    The logo is what the sign-in screen shows, so it stays open. Everything
    else is not public: a printed statement carries a student's name, code and
    what he owes, so it is the manager's alone, and only from the center that
    printed it. A video file belongs to a subject: a signed-in account gets it
    only when it is entitled to that video, the same question the lesson list
    answers, because the file name is not a right to the lesson.
    """
    _refuse_when_the_front_server_owns_the_files()
    head, _, rest = path.partition("/")
    if head == "prints":
        if not request.user.is_authenticated or not request.user.is_staff:
            raise Http404("مش موجود")
        if rest.split("/")[0] != _current_folder():
            raise Http404("مش موجود")
    elif head == "videos":
        if not request.user.is_authenticated:
            raise Http404("مش موجود")
        from video.services import may_fetch_file

        if not may_fetch_file(request.user, path):
            raise Http404("مش موجود")
    return serve_from_folder(request, path, document_root=settings.MEDIA_ROOT)


def urls():
    """The two routes, at the addresses STATIC_URL and MEDIA_URL already name."""
    return [
        re_path(r"^%s(?P<path>.*)$" % re.escape(settings.STATIC_URL.strip("/") + "/"), static_file),
        re_path(r"^%s(?P<path>.*)$" % re.escape(settings.MEDIA_URL.strip("/") + "/"), uploaded_file),
    ]
