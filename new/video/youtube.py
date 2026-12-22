"""Uploading a lesson to the center's own YouTube channel as an unlisted video.

The center connects its own Google account once; the refresh token is kept in
the server's environment, never in the database or the repo. When it is not
configured the app says so plainly instead of pretending.
"""
import json
import os
import urllib.error
import urllib.request

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"


def configured():
    return bool(
        os.environ.get("YOUTUBE_CLIENT_ID")
        and os.environ.get("YOUTUBE_CLIENT_SECRET")
        and os.environ.get("YOUTUBE_REFRESH_TOKEN")
    )


def access_token():
    """A short-lived access token from the center's stored refresh token."""
    data = urllib.parse.urlencode(
        {
            "client_id": os.environ["YOUTUBE_CLIENT_ID"],
            "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
            "refresh_token": os.environ["YOUTUBE_REFRESH_TOKEN"],
            "grant_type": "refresh_token",
        }
    ).encode()
    request = urllib.request.Request(TOKEN_URL, data=data, method="POST")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))["access_token"]


def upload(path, title, description="", privacy="unlisted"):
    """Upload one file as an unlisted video and return its id."""
    if not configured():
        raise RuntimeError("حساب يوتيوب للسنتر مش متظبط على السيرفر.")
    token = access_token()
    body = {
        "snippet": {"title": title[:100], "description": description[:5000]},
        "status": {"privacyStatus": privacy},
    }
    start = urllib.request.Request(
        UPLOAD_URL,
        data=json.dumps(body).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/*",
        },
    )
    with urllib.request.urlopen(start, timeout=30) as response:
        session_url = response.headers["Location"]
    with open(path, "rb") as handle:
        payload = handle.read()
    put = urllib.request.Request(
        session_url,
        data=payload,
        method="PUT",
        headers={"Content-Type": "video/*", "Content-Length": str(len(payload))},
    )
    with urllib.request.urlopen(put, timeout=600) as response:
        return json.loads(response.read().decode("utf-8"))["id"]
