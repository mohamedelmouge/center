"""The student's lesson videos, played inside the page."""
from django.shortcuts import render
from django.views.decorators.http import require_safe

from center.access.guards import student_required
from video import services as video_services


@require_safe
@student_required
def page(request):
    student = request.user.student_profile
    rows = [video_services.video_row(video) for video in video_services.videos_for(student)]
    return render(request, "student/videos/videos.html", {"videos": rows, "student": student})
