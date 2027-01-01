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


def grant(student, video):
    """Write the permanent right if it is not there. Never raises on a repeat."""
    from .models import VideoGrant

    row, _created = VideoGrant.objects.get_or_create(student=student, video=video)
    return row


def grant_for_video(video):
    """A new video is granted to everyone enrolled in its subject right now."""
    from student.models.student import Student

    if video.group_id is None:
        students = Student.objects.filter(active=True)
    else:
        students = Student.objects.filter(enrollments__group_id=video.group_id).distinct()
    count = 0
    for student in students:
        grant(student, video)
        count += 1
    return count


def grant_for_student(student):
    """A student joining a subject gets every video that subject already has."""
    ids = groups_of(student)
    count = 0
    for video in Video.objects.filter(group_id__in=ids):
        grant(student, video)
        count += 1
    for video in Video.objects.filter(group__isnull=True):
        grant(student, video)
        count += 1
    return count


def can_watch(student, video):
    """Enrolled now, or granted before — either one is enough."""
    if video.group_id is None:
        return True
    if video.group_id in groups_of(student):
        return True
    from .models import VideoGrant

    return VideoGrant.objects.filter(student=student, video=video).exists()


def may_fetch_file(user, path):
    """Whether this account may be handed the video file at this media path.

    The library only ever names a file to someone entitled to it, so a direct
    request for /media/videos/<file> has to answer the same question: a video
    belongs to a subject, and knowing its file name is not a right to it.
    """
    video = Video.objects.filter(file=path).select_related("group").first()
    if video is None:
        return False
    if user.is_staff:
        return True
    student = getattr(user, "student_profile", None)
    if student is not None:
        return can_watch(student, video)
    assistant = getattr(user, "assistant_profile", None)
    if assistant is not None:
        return assistant.sees_group(video.group)
    parent = getattr(user, "parent_profile", None)
    if parent is not None:
        for link in parent.links.all():
            if can_watch(link.student, video):
                return True
    return False


def library_for(student):
    """Everything this student may watch: his subjects' videos plus his grants.

    A granted video stays in the library after he leaves the subject; it is
    marked archived so the app can show it under «قديم» instead of the main list.
    """
    from .models import VideoGrant

    allowed = groups_of(student)
    current = {row.pk for row in Video.objects.filter(active=True) if row.group_id is None or row.group_id in allowed}
    granted = set(VideoGrant.objects.filter(student=student).values_list("video_id", flat=True))
    rows = []
    for video in Video.objects.filter(pk__in=current | granted).select_related("group"):
        rows.append((video, video.pk not in current))
    return rows


def library_for_children(children):
    """The same for a parent: the union over the children linked to him."""
    seen = {}
    for child in children:
        for video, archived in library_for(child):
            seen[video.pk] = (video, archived and seen.get(video.pk, (None, True))[1])
    return list(seen.values())
