"""The move from a 3.0 database: the command, its dry run, and the guard."""
import os
import sqlite3
import tempfile

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from api.models.device import Device
from center.db_guard import is_legacy_database
from payment.models import Payment
from student.models import Student

LEGACY_SCHEMA = [
    """create table auth_user (
        id integer primary key, password varchar(128), last_login datetime,
        is_superuser bool, username varchar(150) unique, first_name varchar(150),
        last_name varchar(150), email varchar(254), is_staff bool, is_active bool,
        date_joined datetime)""",
    """create table center_center (
        id integer primary key, name varchar(120), owner varchar(120),
        currency varchar(20), code_start integer, phone_code varchar(6),
        demo_data bool, api_base varchar(200))""",
    """create table center_student (
        id integer primary key, code varchar(20), name varchar(120),
        phone varchar(20), guardian_phone varchar(20), pay_type varchar(20),
        session_price decimal, monthly_fee decimal, paid_through date,
        active bool, created_at datetime, group_id integer, user_id integer)""",
    """create table center_payment (
        id integer primary key, date date, amount decimal, kind varchar(20),
        note varchar(200), student_id integer)""",
    """create table center_teacher (
        id integer primary key, name varchar(120), subject varchar(120),
        phone varchar(20), session_pay decimal)""",
    """create table center_group (
        id integer primary key, name varchar(120), code varchar(20),
        stage_id integer, teacher_id integer, sessions_per_month integer,
        monthly_fee decimal, created_at datetime)""",
    """create table center_schedule (
        id integer primary key, group_id integer, weekday_id integer,
        time time, room varchar(40), created_at datetime)""",
    """create table center_session (
        id integer primary key, group_id integer, date date, slot integer,
        created_at datetime)""",
    """create table center_attendance (
        id integer primary key, date date, time time, status varchar(10),
        collected decimal, group_id integer, student_id integer, session_id integer)""",
    """create table center_expense (
        id integer primary key, date date, title varchar(120), amount decimal,
        category varchar(60))""",
    """create table center_device (
        id integer primary key, key varchar(80) unique, name varchar(120),
        version_code integer, version_name varchar(40), pending integer,
        address varchar(60), last_seen datetime, update_asked_at datetime)""",
]


class LegacyDatabaseTests(TestCase):
    def setUp(self):
        handle, self.path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        conn = sqlite3.connect(self.path)
        for statement in LEGACY_SCHEMA:
            conn.execute(statement)
        conn.execute(
            "insert into auth_user values (99, 'pbkdf2_sha256$x', null, 0, 'oldmanager', "
            "'مدير', '', '', 1, 1, '2025-01-01 10:00:00')"
        )
        conn.execute("insert into center_center values (1, 'سنتر قديم', 'محمد', 'جنيه', 1001, '20', 0, '')")
        conn.execute(
            "insert into center_student values (7, '1001', 'طالب قديم', '01000000000', '', "
            "'monthly', 0, 300, '2025-06-01', 1, '2025-01-02 10:00:00', null, null)"
        )
        conn.execute("insert into center_payment values (3, '2025-06-02', 300, 'monthly', '', 7)")
        conn.execute(
            "insert into center_device values (5, 'phone-key-1', 'موبايل المدير', 21, '3.0', 0, '', "
            "'2025-06-02 10:00:00', null)"
        )
        # 3.0 kept the subject as a word on the group and on the teacher, and the
        # category as a word on the expense.
        conn.execute(
            "insert into center_teacher values (2, 'أ. محمود', 'رياضيات', '01001111111', 120)"
        )
        conn.execute(
            "insert into center_group values (4, 'رياضيات', 'M1', null, 2, 8, 400, '2025-01-02 10:00:00')"
        )
        conn.execute("insert into center_schedule values (1, 4, 1, '16:00', '', '2025-01-02 10:00:00')")
        conn.execute("insert into center_session values (6, 4, '2025-06-02', 1, '2025-06-02 16:00:00')")
        conn.execute(
            "insert into center_attendance values (9, '2025-06-02', '16:00', 'present', 0, 4, 7, 6)"
        )
        conn.execute(
            "insert into center_expense values (11, '2025-06-03', 'إيجار القاعة', 1200, 'إيجار')"
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        os.unlink(self.path)

    def test_copies_the_rows_and_keeps_their_ids(self):
        call_command("import_legacy", self.path, verbosity=0)
        student = Student.objects.get(pk=7)
        self.assertEqual(student.name, "طالب قديم")
        self.assertEqual(student.code, "1001")
        self.assertEqual(Payment.objects.get(pk=3).student_id, 7)
        self.assertEqual(Student.objects.count(), 1)

    def test_a_group_keeps_its_subject_and_a_teacher_his_specialty(self):
        call_command("import_legacy", self.path, verbosity=0)
        from groupe.models import Group
        from groupe.models.subject import Subject
        from teacher.models import Teacher

        group = Group.objects.get(pk=4)
        self.assertEqual(group.name, "رياضيات")
        self.assertTrue(Subject.objects.filter(name="رياضيات").exists())
        self.assertEqual(Teacher.objects.get(pk=2).subject.name, "رياضيات")

    def test_the_lesson_a_mark_points_at_comes_with_it(self):
        from api.models.session import Session
        from attendance.models import Attendance

        call_command("import_legacy", self.path, verbosity=0)
        self.assertEqual(Session.objects.count(), 1)
        mark = Attendance.objects.get(pk=9)
        self.assertEqual(mark.session_id, 6)
        self.assertEqual(mark.status, 1)
        self.assertEqual(mark.status_code, "present")

    def test_an_expense_keeps_its_category_as_a_row(self):
        from money.models import Category, Expense

        call_command("import_legacy", self.path, verbosity=0)
        expense = Expense.objects.get(pk=11)
        self.assertEqual(expense.category.name, "إيجار")
        self.assertEqual(expense.category.kind, Category.KIND_EXPENSE)

    def test_a_known_phone_comes_in_approved(self):
        call_command("import_legacy", self.path, verbosity=0)
        self.assertEqual(Device.objects.get(key="phone-key-1").status, 2)

    def test_dry_run_writes_nothing(self):
        call_command("import_legacy", self.path, dry_run=True, verbosity=0)
        self.assertEqual(Student.objects.count(), 0)
        self.assertEqual(Payment.objects.count(), 0)

    def test_it_refuses_a_center_that_already_has_students(self):
        Student.objects.create(code="1001", name="طالب جديد")
        with self.assertRaises(CommandError):
            call_command("import_legacy", self.path, verbosity=0)

    def test_a_file_that_is_not_a_center_database_is_named_as_such(self):
        handle, path = tempfile.mkstemp(suffix=".sqlite3")
        os.close(handle)
        try:
            with self.assertRaises(CommandError):
                call_command("import_legacy", path, verbosity=0)
        finally:
            os.unlink(path)


class FakeIntrospection:
    def __init__(self, tables):
        self._tables = tables

    def table_names(self):
        return list(self._tables)


class FakeConnection:
    def __init__(self, tables):
        self.introspection = FakeIntrospection(tables)


class LegacyDetectionTests(TestCase):
    def test_an_old_database_is_recognised(self):
        self.assertTrue(is_legacy_database(FakeConnection(["center_student", "center_payment"])))

    def test_a_new_database_is_not(self):
        self.assertFalse(is_legacy_database(FakeConnection(["student_student", "center_student"])))

    def test_an_empty_database_is_not(self):
        self.assertFalse(is_legacy_database(FakeConnection([])))
