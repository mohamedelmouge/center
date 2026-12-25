"""Copy the data of a 3.0 center database into this one.

3.0 kept every table in the ``center`` app, so its tables are ``center_student``,
``center_payment`` and so on. This program keeps the same models but files them
under the app that owns them, so the tables are ``student_student``,
``payment_payment``. Pointing the new code at an old database file therefore
shows an empty center while the old rows sit unread beside it, which is why the
move is a copy and not an in-place migration:

    python manage.py migrate
    python manage.py import_legacy /path/to/old/db.sqlite3 --dry-run
    python manage.py import_legacy /path/to/old/db.sqlite3

The old file is opened read-only and never written. Rows keep their ids so the
relations between them survive.
"""
import sqlite3

from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError
from django.db import connection
from django.db import transaction

from api.models.device import STATUS_APPROVED

LEGACY_PREFIX = "center_"

# Apps that 3.0 never had. There is nothing in an old database to copy for them.
NEW_APPS = {"announcement", "comments", "parent", "printing"}

# The apps this program owns. Everything else - Django's own session and content
# type tables, the auth models - is either copied by hand or not copied at all;
# Django's Session is not this program's Session, and keying by class name alone
# once made the importer copy the framework's table instead of ours.
OWN_APPS = {
    "center", "student", "groupe", "attendance", "payment", "money",
    "exam", "teacher", "video", "assistant", "api",
}

# Models whose rows are copied as they are, in an order that keeps parents
# before children. Anything not listed here is copied after the listed ones.
ORDER = [
    # parents first: a row is written after everything it points at
    "Center", "Reference", "Stage", "Teacher", "Group", "Schedule", "Student",
    "Enrollment", "Session", "Attendance", "SyncMark", "Subscription",
    "Payment", "Expense", "Revenue", "Exam", "Grade", "Video", "Notice",
    "NoticeRead", "Assistant", "AssistantShift", "AssistantMonthNotice",
    "Device", "ApiToken",
]

USER_FIELDS = [
    "id", "password", "last_login", "is_superuser", "username", "first_name",
    "last_name", "email", "is_staff", "is_active", "date_joined",
]


def open_legacy(path):
    try:
        conn = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
        conn.row_factory = sqlite3.Row
        names = {row[0] for row in conn.execute("select name from sqlite_master where type='table'")}
    except sqlite3.Error as error:
        raise CommandError("مش قادر أفتح قاعدة البيانات القديمة: %s" % error)
    if "center_student" not in names:
        raise CommandError(
            "الملف ده مش قاعدة بيانات سنتر 3.0 (مفيش فيه جدول center_student)."
        )
    return conn, names


def legacy_rows(conn, table):
    return [dict(row) for row in conn.execute('select * from "%s"' % table)]


def models_to_copy():
    """Our models, in copy order, without the apps 3.0 never had."""
    found = {}
    for model in apps.get_models():
        label = model._meta.app_label
        if label not in OWN_APPS or label in NEW_APPS:
            continue
        found[model.__name__] = model
    ordered = [found.pop(name) for name in ORDER if name in found]
    return ordered + sorted(found.values(), key=lambda m: m.__name__)


def column_map(model, columns):
    """The model's own columns that the old table also has."""
    wanted = [field.attname for field in model._meta.concrete_fields]
    return [name for name in wanted if name in columns]


class Command(BaseCommand):
    help = "ينقل بيانات قاعدة بيانات السنتر القديمة (3.0) للقاعدة الجديدة"

    def add_arguments(self, parser):
        parser.add_argument("source", help="مسار ملف قاعدة البيانات القديمة (db.sqlite3)")
        parser.add_argument("--dry-run", action="store_true", help="يطبع الأعداد بس، من غير ما يكتب حاجة")
        parser.add_argument("--force", action="store_true", help="يكمّل حتى لو القاعدة الجديدة فيها طلاب")

    def handle(self, *args, **options):
        source = options["source"]
        dry = options["dry_run"]
        conn, names = open_legacy(source)

        if self._already_has_data() and not options["force"]:
            raise CommandError(
                "القاعدة الجديدة فيها طلاب بالفعل. النقل بيتم مرة واحدة على قاعدة فاضية "
                "(استخدم --force لو متأكد)."
            )

        plan = []
        user_rows = legacy_rows(conn, "auth_user") if "auth_user" in names else []
        if user_rows:
            plan.append(("الحسابات", None, user_rows))
        for model in models_to_copy():
            table = LEGACY_PREFIX + model._meta.model_name
            if table not in names:
                continue
            if model._meta.db_table == table and model.objects.exists():
                # Same table name in both programs: the rows are already here
                # (the reference calendar, for instance). Copying them again
                # would collide on their own ids.
                continue
            rows = legacy_rows(conn, table)
            if rows:
                plan.append((model._meta.verbose_name_plural or model.__name__, model, rows))
        groups_table = "center_assistant_groups"
        group_links = legacy_rows(conn, groups_table) if groups_table in names else []

        if not plan:
            raise CommandError("مفيش بيانات في الملف ده تنقل.")

        for label, model, rows in plan:
            self.stdout.write("%-28s %d" % (label, len(rows)))
        if group_links:
            self.stdout.write("%-28s %d" % ("مجموعات المساعدين", len(group_links)))

        if dry:
            self.stdout.write(self.style.WARNING("تجربة بس: مفيش حاجة اتكتبت. شيل --dry-run عشان تنقل فعلاً."))
            return

        with transaction.atomic(), connection.constraint_checks_disabled():
            self._copy_users(user_rows)
            for _label, model, rows in plan:
                if model is not None:
                    self._copy_model(model, rows)
            self._copy_assistant_groups(group_links)

        self.stdout.write(self.style.SUCCESS("خلص النقل. الحسابات: %d" % len(user_rows)))

    # ------------------------------------------------------------------ writes
    def _already_has_data(self):
        try:
            from student.models import Student
        except Exception:
            return False
        return Student.objects.exists()

    def _copy_users(self, rows):
        if not rows:
            return
        User = get_user_model()
        columns = column_map(User, set(rows[0]))
        columns = [name for name in columns if name in USER_FIELDS]
        if not columns:
            return
        existing = set(User.objects.values_list("pk", flat=True))
        fresh = [
            User(**{name: row[name] for name in columns})
            for row in rows
            if row["id"] not in existing
        ]
        User.objects.bulk_create(fresh, batch_size=500)

    def _copy_model(self, model, rows):
        columns = column_map(model, set(rows[0]))
        if not columns:
            return
        objects = [self._row_object(model, row, columns) for row in rows]
        if model.__name__ == "Device":
            # A phone the old server already knew is a phone the center already
            # uses, so it does not wait for approval a second time.
            for row in objects:
                row.status = STATUS_APPROVED
        model.objects.bulk_create(objects, batch_size=500)

    def _row_object(self, model, row, columns):
        """One new row from one old row, including the words that became tables.

        3.0 kept the subject as a word on the group and on the teacher; the new
        tables keep one subject row and point at it. The subject is made from the
        word the old row carries, so nothing is left behind as an empty column.
        """
        data = {name: row[name] for name in columns}
        if model.__name__ == "Group" and row.get("name"):
            data["name"] = row["name"]
        elif model.__name__ == "Teacher" and str(row.get("subject") or "").strip():
            data["subject"] = str(row["subject"]).strip()
        elif model.__name__ in ("Expense", "Revenue") and str(row.get("category") or "").strip():
            # 3.0 kept the category as a word on the row; the new table keeps the
            # words as rows he renames from the money screen.
            data["category"] = str(row["category"]).strip()
        elif model.__name__ == "Payment" and str(row.get("kind") or "").strip() == "session":
            # 3.0 sold single sessions; billing is monthly now, so those rows are
            # kept as "أخرى" and their money is untouched.
            data["kind"] = 2
        return model(**data)

    def _copy_assistant_groups(self, rows):
        if not rows:
            return
        from assistant.models import Assistant
        from groupe.models import Group

        groups = set(Group.objects.values_list("pk", flat=True))
        for row in rows:
            assistant = Assistant.objects.filter(pk=row.get("assistant_id")).first()
            if assistant is not None and row.get("group_id") in groups:
                assistant.groups.add(row["group_id"])
