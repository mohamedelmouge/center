"""Cleaning up notifications that have done their job.

A notification is a nudge, not a record. Once every manager has read past it and
a short grace has passed, it is deleted, so the table does not grow forever.
Anything nobody read stays until it is read, and anything older than the
maximum age goes regardless. Announcements are content and are never touched
here; a comment thread attached to a notification survives it.
"""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from center.models.notice import Notice
from center.models.notice import NoticeRead


def grace_hours():
    return getattr(settings, "NOTICE_READ_GRACE_HOURS", 24)


def max_age_days():
    return getattr(settings, "NOTICE_MAX_AGE_DAYS", 30)


def read_cursor():
    """The seq every manager has already read up to, and when that happened.

    Returns None when no manager has ever opened the notifications screen: then
    nothing counts as read and nothing is deleted for being read.
    """
    rows = list(NoticeRead.objects.values_list("up_to", "updated_at"))
    if not rows:
        return None
    return min(cursor for cursor, _when in rows), min(when for _cursor, when in rows)


def purge_notices(grace=None, max_days=None, dry_run=False):
    """Delete notifications. Returns (read_deleted, expired_deleted)."""
    now = timezone.now()
    days = max_age_days() if max_days is None else max_days
    hours = grace_hours() if grace is None else grace

    expired = Notice.objects.filter(created_at__lt=now - timedelta(days=days))
    expired_count = expired.count()
    expired_ids = list(expired.values_list("pk", flat=True))
    if expired_ids and not dry_run:
        Notice.objects.filter(pk__in=expired_ids).delete()

    read_count = 0
    cursor = read_cursor()
    if cursor is not None:
        up_to, read_at = cursor
        if now - read_at >= timedelta(hours=hours):
            done = Notice.objects.filter(seq__lte=up_to)
            if expired_ids:
                done = done.exclude(pk__in=expired_ids)
            read_count = done.count()
            if read_count and not dry_run:
                done.delete()
    return read_count, expired_count
