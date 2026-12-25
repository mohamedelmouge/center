"""Approving a request is the only way a center's file comes into being."""
import os
import secrets
import string
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from django.utils.text import slugify

from control.models import CenterFile
from control.models import CenterRequest, EnrollmentRequest

SLUG_ALPHABET = string.ascii_lowercase + string.digits
SUFFIX_LENGTH = 6


def make_slug(name, attempts=5):
    """A readable slug plus a random tail, so it cannot be guessed from the name."""
    base = slugify(name, allow_unicode=False)[:24] or "center"
    for _ in range(attempts):
        tail = "".join(secrets.choice(SLUG_ALPHABET) for _ in range(SUFFIX_LENGTH))
        slug = f"{base}-{tail}"
        if not CenterFile.objects.filter(slug=slug).exists():
            return slug
    raise RuntimeError("مش قادر أعمل معرّف فريد للسنتر، جرّب تاني.")


def centers_dir(base=None):
    """Where the center files live: the settings default, or where the caller says."""
    path = Path(base or settings.CENTERS_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path


def file_for(slug, base=None):
    return centers_dir(base) / f"{slug}.sqlite3"


def alias_for(slug):
    """The database alias a center's file is reached through."""
    return f"center_{slug.replace('-', '_')}"


def _register(alias, path):
    """Make this center's file usable in this process, without a restart."""
    from django.db import connections

    if alias in connections.databases:
        return connections.databases[alias]
    template = dict(connections.databases["default"])
    template["NAME"] = str(path)
    connections.databases[alias] = template
    return template


def create_center(request_row, owner_username, owner_password, decided_by=None, base_dir=None):
    """Approve a request: make its file, migrate it, and create its manager.

    Everything here happens on the center's own file. If the migration fails the
    half-made file is removed and the request stays pending, so an approval can
    never leave a center that is not usable.
    """
    from django.core.management import call_command

    slug = make_slug(request_row.name)
    path = file_for(slug, base_dir)
    if path.exists():
        raise RuntimeError("فيه ملف بنفس الاسم بالفعل.")
    alias = alias_for(slug)
    _register(alias, path)
    try:
        call_command("migrate", database=alias, verbosity=0, interactive=False)
        from django.db import connections

        connection = connections[alias]
        with connection.cursor() as cursor:
            cursor.execute("CREATE TABLE IF NOT EXISTS center_identity (slug text)")
            cursor.execute("DELETE FROM center_identity")
            cursor.execute("INSERT INTO center_identity (slug) VALUES (%s)", [slug])
        _create_manager(alias, request_row, owner_username, owner_password)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    row = CenterFile.objects.create(
        slug=slug,
        name=request_row.name,
        owner_username=owner_username,
        path=str(path),
        request=request_row,
    )
    request_row.state = CenterRequest.STATE_APPROVED
    request_row.decided_at = timezone.now()
    request_row.decided_by = _name_of(decided_by)
    request_row.save(update_fields=["state", "decided_at", "decided_by"])
    return row


def _create_manager(alias, request_row, username, password):
    """The center's first account, created inside the center's own file."""
    from django.contrib.auth.hashers import make_password
    from django.db import connections

    with connections[alias].cursor() as cursor:
        cursor.execute(
            "INSERT INTO auth_user (password, is_superuser, username, first_name, last_name,"
            " email, is_staff, is_active, date_joined) VALUES (%s, 1, %s, %s, '', '', 1, 1, %s)",
            [make_password(password), username, request_row.owner_name, timezone.now()],
        )
        cursor.execute(
            "INSERT INTO accounts_passwordstate (user_id, must_change, changed_at, given_by_id, given_at)"
            " SELECT id, 1, NULL, NULL, NULL FROM auth_user WHERE username = %s",
            [username],
        )


def identity_of(path):
    """The slug written inside a center file, or empty when it is not one."""
    import sqlite3

    try:
        connection = sqlite3.connect(str(path))
        try:
            row = connection.execute("select slug from center_identity").fetchone()
        finally:
            connection.close()
    except sqlite3.Error:
        return ""
    return (row or [""])[0]


def _name_of(user):
    if user is None:
        return ""
    return (getattr(user, "username", "") or "")[:150]


def reject(request_row, decided_by=None):
    request_row.state = CenterRequest.STATE_REJECTED
    request_row.decided_at = timezone.now()
    request_row.decided_by = _name_of(decided_by)
    request_row.save(update_fields=["state", "decided_at", "decided_by"])
    return request_row


def approve_enrollment(row, manager_name=""):
    """A center says yes: the student exists in that center's own file from now on.

    The name and the phone are copied once, here. After this the center's row is
    the center's own record and nothing syncs it back.
    """
    from student.models.student import Student
    from center.services.codes import next_student_code

    alias = alias_for(row.center.slug)
    _register(alias, row.center.path)
    code = next_student_code(using=alias)
    student = Student.objects.using(alias).create(
        code=code,
        name=row.account.name,
        phone=row.account.phone,
        guardian_phone="",
        central_id=row.account.pk,
    )
    # No class yet: the center puts him in one from its own screen, the same way
    # it does for a walk-in it just typed in.
    row.state = EnrollmentRequest.STATE_APPROVED
    row.decided_at = timezone.now()
    row.student_id = student.pk
    row.save(update_fields=["state", "decided_at", "student_id"])
    return student


def reject_enrollment(row):
    """A center says no. No reason is recorded, and the phone is told just that."""
    row.state = EnrollmentRequest.STATE_REJECTED
    row.decided_at = timezone.now()
    row.save(update_fields=["state", "decided_at"])
    return row


def register_alias(slug, base=None):
    """Make this center's file usable in this process, by its slug."""
    alias = alias_for(slug)
    _register(alias, file_for(slug, base))
    return alias
