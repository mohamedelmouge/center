"""Which videos a student may see, and what the payload looks like."""
import re
from urllib.parse import parse_qs, urlparse

from student.models.enrollment import Enrollment

from .models import Video

YOUTUBE_HOSTS = ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "youtube-nocookie.com")


def youtube_id(url):
    """The video id of a YouTube link, or "" for anything else."""
    try:
        parsed = urlparse(str(url or "").strip())
    except ValueError:
        return ""
    host = (parsed.netloc or "").lower()
    if host not in YOUTUBE_HOSTS:
        return ""
    if host == "youtu.be":
        return parsed.path.strip("/").split("/")[0]
    if parsed.path.startswith("/shorts/") or parsed.path.startswith("/embed/"):
        parts = [part for part in parsed.path.split("/") if part]
        return parts[1] if len(parts) > 1 else ""
    return (parse_qs(parsed.query).get("v") or [""])[0]


def video_thumb(url_or_id):
    ident = url_or_id if re.fullmatch(r"[\w-]{6,32}", str(url_or_id or "")) else youtube_id(url_or_id)
    return f"https://i.ytimg.com/vi/{ident}/hqdefault.jpg" if ident else ""


def groups_of(student):
    ids = set(Enrollment.objects.filter(student=student).values_list("group_id", flat=True))
    if student.group_id:
        ids.add(student.group_id)
    return ids


def videos_for(student):
    """Only the videos this student is entitled to: his subjects, or everyone's."""
    allowed = groups_of(student)
    rows = Video.objects.filter(active=True).select_related("group")
    return [row for row in rows if row.group_id is None or row.group_id in allowed]


def videos_for_children(children):
    """The same rule for a parent: the union over the children linked to him."""
    allowed = set()
    for child in children:
        allowed |= groups_of(child)
    rows = Video.objects.filter(active=True).select_related("group")
    return [row for row in rows if row.group_id is None or row.group_id in allowed]


def video_row(video):
    """The payload. The link only ever leaves the server for someone entitled to it."""
    return {
        "id": video.pk,
        "title": video.title,
        "note": video.note,
        "group": video.group.name if video.group_id else "",
        "youtube_id": video.youtube_id,
        "embed": video.embed_url,
        "watch": video.watch_url,
        "thumb": video_thumb(video.youtube_id or video.url),
        "local": bool(video.file),
        "file_url": video.file.url if video.file else "",
        "date": video.created_at,
    }


def student_videos(limit=None):
    """Kept for older callers: every visible video, newest first."""
    rows = Video.objects.filter(active=True)
    return list(rows[:limit] if limit else rows)
