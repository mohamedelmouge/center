"""Who an announcement reaches, and who has read it."""
from django.utils import timezone

from center.models.notice import Notice
from parent.models import ParentLink
from student.models.student import Student

from .models import AUDIENCE_CENTER
from .models import AUDIENCE_GROUP
from .models import AUDIENCE_PARENTS
from .models import AUDIENCE_STUDENT
from .models import STATUS_PUBLISHED
from .models import STATUS_STOPPED
from .models import Announcement
from .models import AnnouncementRead


def audience_students(announcement):
    """The students this announcement is about (parents-only ones still name their students)."""
    if announcement.audience == AUDIENCE_STUDENT and announcement.student_id:
        return Student.objects.filter(pk=announcement.student_id)
    if announcement.audience == AUDIENCE_GROUP and announcement.group_id:
        return Student.objects.filter(enrollments__group_id=announcement.group_id).distinct()
    if announcement.audience == AUDIENCE_CENTER:
        return Student.objects.filter(active=True)
    if announcement.audience == AUDIENCE_PARENTS and announcement.group_id:
        return Student.objects.filter(enrollments__group_id=announcement.group_id).distinct()
    return Student.objects.filter(active=True)


def live_for_student(student):
    """Published announcements a student may see."""
    now = timezone.now()
    rows = Announcement.objects.filter(status=STATUS_PUBLISHED).filter(
        models_q_live(now)
    )
    visible = []
    for row in rows:
        if row.audience == AUDIENCE_CENTER:
            visible.append(row)
        elif row.audience == AUDIENCE_GROUP and row.group_id and student.enrollments.filter(group_id=row.group_id).exists():
            visible.append(row)
        elif row.audience == AUDIENCE_STUDENT and row.student_id == student.pk:
            visible.append(row)
    return visible


def live_for_parent(user):
    """Published announcements a parent may see, for the children linked to him."""
    now = timezone.now()
    children = list(Student.objects.filter(parent_links__parent__user=user).distinct())
    if not children:
        return []
    group_ids = set()
    student_ids = set()
    for child in children:
        student_ids.add(child.pk)
        group_ids.update(child.enrollments.values_list("group_id", flat=True))
        if child.group_id:
            group_ids.add(child.group_id)
    visible = []
    for row in Announcement.objects.filter(status=STATUS_PUBLISHED).filter(models_q_live(now)):
        if row.audience in (AUDIENCE_CENTER, AUDIENCE_PARENTS) and not row.group_id and not row.student_id:
            visible.append(row)
        elif row.audience in (AUDIENCE_GROUP, AUDIENCE_PARENTS) and row.group_id in group_ids:
            visible.append(row)
        elif row.audience == AUDIENCE_STUDENT and row.student_id in student_ids:
            visible.append(row)
    return visible


def models_q_live(now):
    from django.db.models import Q

    return Q(publish_at__isnull=True) | Q(publish_at__lte=now)


def publish(announcement, when=None):
    """Make it live now (or at `when`) and mirror it into the old Notice stream."""
    announcement.status = STATUS_PUBLISHED
    if when is not None:
        announcement.publish_at = when
    elif announcement.publish_at is None:
        announcement.publish_at = timezone.now()
    announcement.save(update_fields=["status", "publish_at", "updated_at"])
    if announcement.notice_id is None:
        notice = Notice.objects.create(
            title=announcement.title[:160],
            body=(announcement.body or "")[:400],
            kind="announcement",
        )
        announcement.notice = notice
        announcement.save(update_fields=["notice"])
    return announcement


def stop(announcement):
    announcement.status = STATUS_STOPPED
    announcement.save(update_fields=["status", "updated_at"])
    return announcement


def mark_read(announcement, user):
    row, _created = AnnouncementRead.objects.get_or_create(announcement=announcement, user=user)
    return row


def read_ids(user):
    return set(AnnouncementRead.objects.filter(user=user).values_list("announcement_id", flat=True))


def readers(announcement):
    return AnnouncementRead.objects.filter(announcement=announcement).select_related("user").order_by("read_at")


def reader_count(announcement):
    return AnnouncementRead.objects.filter(announcement=announcement).count()


def payload(announcement, user=None):
    return {
        "id": announcement.pk,
        "title": announcement.title,
        "body": announcement.body,
        "audience": announcement.audience,
        "group_id": announcement.group_id,
        "student_id": announcement.student_id,
        "publish_at": announcement.publish_at.isoformat() if announcement.publish_at else "",
        "created_at": announcement.created_at.isoformat() if announcement.created_at else "",
        "read": bool(user and AnnouncementRead.objects.filter(announcement=announcement, user=user).exists()),
    }
