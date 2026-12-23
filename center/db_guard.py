"""Recognise a 3.0 database before anything tries to migrate it in place.

3.0 filed every table under the ``center`` app. This program files them under
the app that owns each one, so an old database file cannot be migrated: its
tables are the old ones and the new code reads different names. Without this
guard the attempt stops halfway through with an index-name clash and leaves a
half-migrated file, which is the worst of both worlds. With it, the person sees
one clear sentence and the command that does the move.
"""
from django.core.checks import Error
from django.core.management.base import CommandError
from django.db import connections
from django.db.models.signals import pre_migrate

MESSAGE = (
    "قاعدة البيانات دي من النسخة القديمة (3.0)، ومينفعش تتحدّث في مكانها: "
    "النسخة الجديدة بتحفظ البيانات في جداول باسم مختلف."
)
HINT = (
    "شغّل النسخة الجديدة على قاعدة بيانات جديدة، وبعدين انقل بياناتك بالحرف ده: "
    "python manage.py import_legacy <مسار db.sqlite3 القديم> "
    "(زوّد --dry-run الأول لو عايز تشوف الأعداد من غير ما تكتب حاجة)."
)


def is_legacy_database(connection):
    try:
        tables = set(connection.introspection.table_names())
    except Exception:
        return False
    return "center_student" in tables and "student_student" not in tables


def stop_migration(sender, using=None, **kwargs):
    connection = connections[using or "default"]
    if is_legacy_database(connection):
        raise CommandError("%s\n%s" % (MESSAGE, HINT))


def check_for_legacy_database(app_configs=None, **kwargs):
    if is_legacy_database(connections["default"]):
        return [Error(MESSAGE, hint=HINT, id="center.E001")]
    return []


def connect():
    pre_migrate.connect(stop_migration, dispatch_uid="center.stop_legacy_migration")
