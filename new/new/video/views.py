"""The playback page: the only place a lesson video is ever rendered.

The YouTube address never reaches the page as a link the student can copy: the
page holds an iframe and nothing else. Sharing options the embed API still
supports are switched off (rel=0, modestbranding=1, no info overlay).
"""
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_safe

from student.models.enrollment import Enrollment

from . import grants
from .models import Video


def _allowed(video, user):
    """Re-check the entitlement at request time, not at list time."""
    if video.group_id is None:
        return True
    student = getattr(user, "student_profile", None)
    if student is not None:
        if student.group_id == video.group_id:
            return True
        return Enrollment.objects.filter(student=student, group_id=video.group_id).exists()
    parent = getattr(user, "parent_profile", None)
    if parent is not None:
        from student.models.student import Student

        children = Student.objects.filter(parent_links__parent=parent).distinct()
        for child in children:
            if child.group_id == video.group_id:
                return True
            if Enrollment.objects.filter(student=child, group_id=video.group_id).exists():
                return True
    return False


@require_safe
def play(request, pk, token):
    grant = grants.read_grant(token)
    if grant is None or grant.get("v") != int(pk):
        raise Http404("الرابط انتهت صلاحيته.")
    if not request.user.is_authenticated or request.user.pk != grant.get("u"):
        raise Http404("الرابط مش لحسابك.")
    video = Video.objects.filter(pk=pk, active=True).first()
    if video is None or not _allowed(video, request.user):
        raise Http404("الفيديو مش متاح لحسابك.")
    return render(request, "video/play.html", {"video": video})


@require_safe
def thumb(request, pk, token):
    """The picture, fetched through the server so the video id never leaves it."""
    grant = grants.read_grant(token)
    if grant is None or grant.get("v") != int(pk):
        raise Http404("الرابط انتهت صلاحيته.")
    if not request.user.is_authenticated or request.user.pk != grant.get("u"):
        raise Http404("الرابط مش لحسابك.")
    video = Video.objects.filter(pk=pk, active=True).first()
    if video is None or not _allowed(video, request.user) or not video.youtube_id:
        raise Http404("مفيش صورة.")
    import urllib.request

    from django.http import HttpResponse

    try:
        with urllib.request.urlopen(
            f"https://i.ytimg.com/vi/{video.youtube_id}/hqdefault.jpg", timeout=10
        ) as response:
            data = response.read()
    except Exception:
        raise Http404("مفيش صورة.")
    return HttpResponse(data, content_type="image/jpeg", headers={"Cache-Control": "private, max-age=600"})
