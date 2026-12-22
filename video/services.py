
YOUTUBE_HOSTS = ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be")


def youtube_id(url):
    """The video id of a YouTube link, or "" for anything else.

    Only used to show a picture next to the title; the link itself is what the
    phone opens, whatever it points at.
    """
    import re as _re
    from urllib.parse import parse_qs, urlparse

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


def video_thumb(url):
    ident = youtube_id(url)
    return f"https://i.ytimg.com/vi/{ident}/hqdefault.jpg" if ident else ""


def student_videos(limit=None):
    """The videos the center has made visible, newest first."""
    from center.models import Video

    rows = Video.objects.filter(active=True)
    return list(rows[:limit] if limit else rows)


def video_row(video):
    return {
        "id": video.pk,
        "title": video.title,
        "url": video.url,
        "note": video.note,
        "thumb": video_thumb(video.url),
        "date": video.created_at,
    }
