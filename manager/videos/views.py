"""Videos: paste an unlisted YouTube link, upload a file, or send a file to YouTube."""
import os

from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center.access.guards import guarded
from center.access.guards import management_required
from groupe.models.group import Group
from video import services as video_services
from video import youtube
from video.models import SOURCE_FILE
from video.models import SOURCE_LINK
from video.models import SOURCE_YOUTUBE
from video.models import Video


@management_required
def videos_page(request):
    videos = list(Video.objects.select_related("group"))
    return render(
        request,
        "manager/videos/videos.html",
        {
            "videos": videos,
            "shown": sum(1 for row in videos if row.active),
            "groups": Group.objects.order_by("subject__name"),
            "youtube_ready": youtube.configured(),
        },
    )


def _group_from(request):
    group_id = request.POST.get("group") or None
    return Group.objects.filter(pk=group_id).first() if group_id else None


@require_POST
@guarded
def video_add(request):
    """The default route: a link to an unlisted YouTube video."""
    title = str(request.POST.get("title") or "").strip()
    url = str(request.POST.get("url") or "").strip()
    note = str(request.POST.get("note") or "").strip()[:200]
    group = _group_from(request)
    if not title:
        messages.error(request, "اكتب عنوان الفيديو.")
        return redirect("videos")
    ident = video_services.youtube_id(url)
    if ident:
        video = Video.objects.create(
            title=title[:160], note=note, group=group, source=SOURCE_YOUTUBE, youtube_id=ident,
            created_by=request.user,
        )
        messages.success(request, f"تمت إضافة «{video.title}» من يوتيوب.")
        return redirect("videos")
    if not url.lower().startswith(("http://", "https://")):
        messages.error(request, "الصق لينك يوتيوب، أو ارفع ملف فيديو.")
        return redirect("videos")
    video = Video.objects.create(
        title=title[:160], note=note, group=group, source=SOURCE_LINK, url=url, created_by=request.user
    )
    messages.success(request, f"تمت إضافة «{video.title}» كلينك خارجي.")
    return redirect("videos")


VIDEO_EXTENSIONS = (".mp4", ".m4v", ".webm", ".mkv", ".mov", ".3gp", ".avi")
VIDEO_MAX_BYTES = 512 * 1024 * 1024


@require_POST
@guarded
def video_upload(request):
    """A file that stays on this server — kept working for centers already using it."""
    title = str(request.POST.get("title") or "").strip()
    upload = request.FILES.get("file")
    note = str(request.POST.get("note") or "").strip()[:200]
    group = _group_from(request)
    if not title or upload is None:
        messages.error(request, "اكتب العنوان واختار ملف الفيديو.")
        return redirect("videos")
    # The picker in the browser says "video/*", and a picker is a hint. A file
    # that is not a video would be handed back later from /media/videos/ with
    # whatever type its name claims, and a page can run as the app that opened
    # it; a file of any size can fill the disk the center runs on.
    name = str(getattr(upload, "name", "") or "").lower()
    if not name.endswith(VIDEO_EXTENSIONS):
        messages.error(request, "الملف لازم يكون فيديو (mp4 أو webm أو mkv أو mov).")
        return redirect("videos")
    if upload.size and upload.size > VIDEO_MAX_BYTES:
        messages.error(request, "الملف أكبر من ٥١٢ ميجا. اضغطه أو ارفعه على يوتيوب.")
        return redirect("videos")
    video = Video.objects.create(
        title=title[:160], note=note, group=group, source=SOURCE_FILE, file=upload, created_by=request.user
    )
    messages.success(request, f"تم رفع «{video.title}» على السيرفر.")
    return redirect("videos")


@require_POST
@guarded
def video_to_youtube(request, pk):
    """Send a local file to the center's own channel as unlisted, then drop the local copy."""
    video = get_object_or_404(Video, pk=pk)
    if not video.file:
        messages.error(request, "الفيديو ده مش ملف على السيرفر.")
        return redirect("videos")
    if not youtube.configured():
        messages.error(request, "حساب يوتيوب للسنتر مش متظبط على السيرفر (YOUTUBE_CLIENT_ID/SECRET/REFRESH_TOKEN).")
        return redirect("videos")
    try:
        ident = youtube.upload(video.file.path, video.title, video.note, privacy="unlisted")
    except Exception as exc:  # a failed upload must never lose the row
        messages.error(request, f"الرفع على يوتيوب فشل: {exc}")
        return redirect("videos")
    video.youtube_id = ident
    video.source = SOURCE_YOUTUBE
    path = video.file.path
    video.file.delete(save=False)
    video.save(update_fields=["youtube_id", "source"])
    try:
        os.remove(path)
    except OSError:
        pass
    messages.success(request, f"«{video.title}» اترفع على يوتيوب غير مدرج، والملف اتشال من السيرفر.")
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
    """Rows are never deleted: a video that reached a student stays his.

    Removing it here only takes it out of the list; the students who already had
    it keep watching it, and their grants are untouched.
    """
    video = get_object_or_404(Video, pk=pk)
    video.active = False
    video.save(update_fields=["active"])
    messages.success(request, f"تم شيل الفيديو «{video.title}» من القايمة. الطلبة اللي كان عندهم بيفضل معاهم.")
    return redirect("videos")
