"""Short-lived playback grants.

A grant is signed with the server's key, names one video and one user, and dies
after a few minutes. The playback page re-checks the grant and the enrollment on
every request, so a forwarded URL stops working for anyone else, and stops
working at all once it expires.
"""
from django.core import signing

SALT = "center.video.play"
MAX_AGE = 600  # ten minutes


def make_grant(video_id, user_id, minutes=10):
    return signing.dumps({"v": int(video_id), "u": int(user_id)}, salt=SALT)


def read_grant(token, max_age=MAX_AGE):
    """{'v': video_id, 'u': user_id} or None when the token is bad or too old."""
    try:
        return signing.loads(token, salt=SALT, max_age=max_age)
    except signing.BadSignature:
        return None
    except signing.SignatureExpired:
        return None
