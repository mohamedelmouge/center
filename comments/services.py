"""Reading and writing comment threads."""
from center.models.notice import Notice

from .models import ENTITY_NUMBERS
from .models import ROLE_CENTER
from .models import ROLE_PARENT
from .models import Comment


def thread(entity, entity_id):
    wanted = ENTITY_NUMBERS.get(str(entity).strip(), entity)
    return Comment.objects.filter(entity=wanted, entity_id=entity_id).select_related("author")


def threads_for_student(student):
    """Every comment about one student, oldest first, with its record named."""
    return Comment.objects.filter(student=student).select_related("author").order_by("created_at", "id")


def counts_for(student):
    """How many unread comments the center still has for this student."""
    return Comment.objects.filter(student=student, read_by_center=False).count()


def add(user, student, entity, entity_id, body, client_id=None, role=ROLE_PARENT):
    """Write one comment. The same client id twice returns the first row, never a duplicate."""
    body = (body or "").strip()
    if not body:
        return None, "empty"
    if client_id:
        existing = Comment.objects.filter(client_id=client_id).first()
        if existing is not None:
            return existing, "duplicate"
    row = Comment.objects.create(
        entity=ENTITY_NUMBERS.get(str(entity).strip(), entity),
        entity_id=int(entity_id),
        student=student,
        author=user,
        author_role=role,
        body=body[:1000],
        client_id=client_id or None,
        read_by_center=(role == ROLE_CENTER),
        read_by_parent=(role == ROLE_PARENT),
    )
    if role == ROLE_PARENT:
        notify_center(row)
    return row, "created"


def notify_center(comment):
    """A new parent comment becomes a notice the manager sees in the app."""
    title = f"تعليق من ولي أمر {comment.student.name}"[:160]
    Notice.objects.create(title=title, body=comment.body[:400], kind=Notice.KIND_PARENT_COMMENT)


def mark_read_by_center(student):
    return Comment.objects.filter(student=student, read_by_center=False).update(read_by_center=True)


def mark_read_by_parent(student):
    return Comment.objects.filter(student=student, read_by_parent=False).update(read_by_parent=True)


def payload(row):
    return {
        "id": row.pk,
        "entity": row.entity,
        "entity_id": row.entity_id,
        "student_id": row.student_id,
        "role": row.author_role,
        "author": (row.author.get_full_name() or row.author.username) if row.author else "",
        "body": row.body,
        "created_at": row.created_at.isoformat() if row.created_at else "",
        "client_id": row.client_id or "",
    }
