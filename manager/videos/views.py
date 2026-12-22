from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center.access.guards import guarded
from center.models.videos import Video

def videos_page(request):
    """The list the students see, and the one field that adds to it."""
    videos = list(Video.objects.all())
    return render(
        request,
        "manager/videos/videos.html",
        {"videos": videos, "shown": sum(1 for row in videos if row.active)},
    )


@require_POST
@guarded
def video_add(request):
    title = str(request.POST.get("title") or "").strip()
    url = str(request.POST.get("url") or "").strip()
    note = str(request.POST.get("note") or "").strip()[:200]
    if not title:
        messages.error(request, "اكتب عنوان الفيديو.")
        return redirect("videos")
    if not url.lower().startswith(("http://", "https://")):
        messages.error(request, "اللينك لازم يبدأ بـ http:// أو https://")
        return redirect("videos")
    if len(url) > 500:
        messages.error(request, "اللينك طويل أوي.")
        return redirect("videos")
    video = Video.objects.create(title=title[:160], url=url, note=note)
    messages.success(request, f"تمت إضافة الفيديو «{video.title}» — هيظهر للطلبة في التطبيق.")
    return redirect("videos")


@require_POST
@guarded
def video_toggle(request, pk):
    video = get_object_or_404(Video, pk=pk)
    video.active = not video.active
    video.save(update_fields=["active"])
    state = "ظاهر للطلبة" if video.active else "متشال من القايمة"
    messages.success(request, f"«{video.title}» بقى {state}")
    return redirect("videos")


@require_POST
@guarded
def video_delete(request, pk):
    video = get_object_or_404(Video, pk=pk)
    title = video.title
    video.delete()
    messages.success(request, f"تم حذف الفيديو «{title}»")
    return redirect("videos")
