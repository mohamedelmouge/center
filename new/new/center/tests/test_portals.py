"""Two portals over one database: who gets in, and who is kept out.

These tests are about authorisation, not about rendering. Each one drives the
real views with a real session and then checks both the response and the rows
in the database, so a page that "looks right" but writes anyway still fails.
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, TestCase
from django.urls import reverse

from center import services
from center.auth.views import FAIL_LIMIT
from center.demo import DEMO_PASSWORD
from attendance.models.attendance import Attendance
from center.models.center import Center
from exam.models.exam import Exam
from exam.models.grade import Grade
from groupe.models.group import Group
from payment.models.payment import Payment
from center.models.reference import Reference
from center.models.stage import Stage
from student.models.student import Student
from teacher.models import Teacher
from groupe.models.schedule import Schedule
from center.tests.helpers import (
    MANAGER_PASSWORD,
    STUDENT_PASSWORD,
    make_manager,
    make_student_account,
    signed_in,
)

User = get_user_model()

MANAGEMENT_GETS = [
    ("dashboard", []),
    ("attendance", []),
    ("students", []),
    ("student_new", []),
    ("accounts", []),
    ("groups", []),
    ("group_new", []),
    ("exams", []),
    ("exam_new", []),
    ("payments", []),
    ("money", []),
    ("teachers", []),
    ("teacher_new", []),
    ("reports", []),
    ("cards", []),
    ("settings", []),
    ("backup", []),
]

STUDENT_GETS = [
    ("student_home", []),
    ("student_attendance", []),
    ("student_grades", []),
    ("student_payments", []),
    ("student_card", []),
]


class PortalBase(TestCase):
    def setUp(self):
        cache.clear()
        self.center = Center.get()
        self.center.name = "سنتر الاختبار"
        self.center.owner = "المدير"
        self.center.currency = "ج.م"
        self.center.phone_code = "20"
        self.center.code_start = 2001
        self.center.save()

        self.stage = Stage.objects.create(name="ثانوي", sort=1)
        self.teacher = Teacher.objects.create(name="أ. تجريبي", subject="رياضيات", session_pay=Decimal("120"))
        self.today = services.today()

        self.manager = make_manager()

        self.group_a = Group.objects.create(
            name="مجموعة ألفا", stage=self.stage, teacher=self.teacher,
            sessions_per_month=8, session_price=Decimal("60"), monthly_fee=Decimal("400"),
        )
        Schedule.objects.create(group=self.group_a, weekday=Reference.objects.get(kind="weekday", key=str(services.js_weekday(self.today))))
        self.group_b = Group.objects.create(
            name="مجموعة بيتا", stage=self.stage, teacher=self.teacher,
            sessions_per_month=8, session_price=Decimal("70"), monthly_fee=Decimal("500"),
        )

        self.student_a = Student.objects.create(
            code="2001", name="سلمى ألفا", group=self.group_a, phone="01000000001",
            pay_type=Student.PAY_MONTH, monthly_fee=Decimal("400"), paid_through=services.month_key(self.today),
        )
        self.student_b = Student.objects.create(
            code="2002", name="زياد بيتا", group=self.group_b, phone="01000000002",
            pay_type=Student.PAY_SESSION, session_price=Decimal("70"),
        )

        Attendance.objects.create(student=self.student_a, group=self.group_a, date=self.today)
        Attendance.objects.create(student=self.student_b, group=self.group_b, date=self.today - timedelta(days=1))
        Payment.objects.create(student=self.student_a, date=self.today, amount=Decimal("400"), kind=Payment.KIND_MONTH)
        Payment.objects.create(student=self.student_b, date=self.today, amount=Decimal("987"), kind=Payment.KIND_SESSION)

        self.exam_a = Exam.objects.create(group=self.group_a, title="امتحان ألفا", date=self.today, max_score=Decimal("20"))
        self.exam_b = Exam.objects.create(group=self.group_b, title="امتحان بيتا", date=self.today, max_score=Decimal("20"))
        Grade.objects.create(exam=self.exam_a, student=self.student_a, score=Decimal("18"))
        Grade.objects.create(exam=self.exam_b, student=self.student_b, score=Decimal("9"))

        self.user_a = make_student_account(self.student_a)
        self.user_b = make_student_account(self.student_b)

    def student_client(self, user=None, password=STUDENT_PASSWORD):
        return signed_in(user or self.user_a, password)

    def manager_client(self):
        return signed_in(self.manager, MANAGER_PASSWORD)


# ---------------------------------------------------------------------------
# signed out
# ---------------------------------------------------------------------------
class SignedOutTests(PortalBase):
    def test_every_management_page_sends_a_signed_out_visitor_to_the_login_page(self):
        for name, args in MANAGEMENT_GETS:
            with self.subTest(page=name):
                response = self.client.get(reverse(name, args=args))
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("login"), response["Location"])

    def test_every_student_page_sends_a_signed_out_visitor_to_the_login_page(self):
        for name, args in STUDENT_GETS:
            with self.subTest(page=name):
                response = self.client.get(reverse(name, args=args))
                self.assertEqual(response.status_code, 302)
                self.assertIn(reverse("login"), response["Location"])

    def test_signed_out_writes_change_nothing(self):
        students = Student.objects.count()
        payments = Payment.objects.count()
        attendance = Attendance.objects.count()
        posts = [
            ("attendance_scan", [], {"code": "2001"}),
            ("student_new", [], {"name": "دخيل", "code": "2999", "pay_type": "month"}),
            ("payment_collect", [], {"student_id": self.student_a.pk}),
            ("payment_add", [], {"student": self.student_a.pk, "amount": "1", "date": self.today}),
            ("expense_add", [], {"title": "دخيل", "amount": "1", "date": self.today}),
            ("wipe", [], {}),
            ("load_demo", [], {}),
            ("account_create", [], {"student_id": self.student_a.pk, "password": "Whatever!2026"}),
            ("account_delete", [], {"student_id": self.student_b.pk}),
        ]
        for name, args, payload in posts:
            with self.subTest(action=name):
                response = self.client.post(reverse(name, args=args), payload)
                self.assertEqual(response.status_code, 302)
        self.assertEqual(Student.objects.count(), students)
        self.assertEqual(Payment.objects.count(), payments)
        self.assertEqual(Attendance.objects.count(), attendance)
        self.assertEqual(User.objects.filter(is_staff=True).count(), 1)
        self.assertEqual(User.objects.filter(student_profile__isnull=False).count(), 2)

    def test_the_backup_export_is_not_reachable_without_signing_in(self):
        response = self.client.get(reverse("backup"))
        self.assertEqual(response.status_code, 302)
        self.assertNotIn("students", response.content.decode())

    def test_root_sends_a_visitor_to_the_login_page_once_a_manager_exists(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])


# ---------------------------------------------------------------------------
# a student account
# ---------------------------------------------------------------------------
class StudentCannotUseTheManagementPortalTests(PortalBase):
    def test_every_management_page_is_forbidden_for_a_student(self):
        client = self.student_client()
        pages = MANAGEMENT_GETS + [
            ("student_edit", [self.student_b.pk]),
            ("group_sheet", [self.group_a.pk]),
            ("group_edit", [self.group_a.pk]),
            ("exam_grades", [self.exam_a.pk]),
            ("group_whatsapp", [self.group_a.pk]),
            ("teacher_edit", [self.teacher.pk]),
        ]
        for name, args in pages:
            with self.subTest(page=name):
                response = client.get(reverse(name, args=args))
                self.assertEqual(response.status_code, 403, f"{name} opened for a student")

    def test_every_management_write_is_refused_and_changes_nothing(self):
        client = self.student_client()
        before = {
            "students": Student.objects.count(),
            "payments": Payment.objects.count(),
            "attendance": Attendance.objects.count(),
            "users": User.objects.count(),
            "groups": Group.objects.count(),
            "center": Center.get().name,
        }
        posts = [
            ("attendance_scan", [], {"code": "2001"}),
            ("student_new", [], {"name": "طالب من حساب طالب", "code": "2999", "pay_type": "month"}),
            ("student_edit", [self.student_a.pk], {"name": "تغيير", "code": "2001", "pay_type": "month"}),
            ("student_delete", [self.student_a.pk], {}),
            ("group_new", [], {"name": "مجموعة من حساب طالب", "sessions_per_month": "8"}),
            ("group_delete", [self.group_b.pk], {}),
            ("group_mark", [self.group_a.pk], {"student_id": self.student_a.pk}),
            ("group_makeup", [self.group_b.pk], {"student_id": self.student_a.pk}),
            ("attendance_delete", [Attendance.objects.first().pk], {}),
            ("payment_collect", [], {"student_id": self.student_a.pk}),
            ("payment_add", [], {"student": self.student_a.pk, "amount": "9999", "date": self.today}),
            ("payment_delete", [Payment.objects.first().pk], {}),
            ("expense_add", [], {"title": "مصروف", "amount": "50", "date": self.today}),
            ("revenue_add", [], {"title": "إيراد", "amount": "50", "date": self.today}),
            ("teacher_new", [], {"name": "مدرس"}),
            ("teacher_delete", [self.teacher.pk], {}),
            ("stage_add", [], {"name": "مرحلة"}),
            ("exam_new", [], {"title": "امتحان", "group": self.group_a.pk, "date": self.today, "max_score": "10"}),
            ("exam_grades", [self.exam_a.pk], {f"score_{self.student_a.pk}": "1"}),
            ("exam_delete", [self.exam_a.pk], {}),
            ("settings", [], {"name": "اسم جديد"}),
            ("load_demo", [], {}),
            ("wipe", [], {}),
            ("account_create", [], {"student_id": self.student_a.pk, "password": "Whatever!2026"}),
            ("account_password", [], {"student_id": self.student_b.pk, "password": "Whatever!2026"}),
            ("account_toggle", [], {"student_id": self.student_b.pk}),
            ("account_delete", [], {"student_id": self.student_b.pk}),
        ]
        for name, args, payload in posts:
            with self.subTest(action=name):
                response = client.post(reverse(name, args=args), payload)
                self.assertEqual(response.status_code, 403, f"{name} accepted a student's write")
        self.assertEqual(Student.objects.count(), before["students"])
        self.assertEqual(Payment.objects.count(), before["payments"])
        self.assertEqual(Attendance.objects.count(), before["attendance"])
        self.assertEqual(User.objects.count(), before["users"])
        self.assertEqual(Group.objects.count(), before["groups"])
        self.assertEqual(Center.get().name, before["center"])
        self.student_a.refresh_from_db()
        self.assertEqual(self.student_a.name, "سلمى ألفا")
        self.assertEqual(Grade.objects.get(exam=self.exam_a, student=self.student_a).score, Decimal("18"))

    def test_a_student_cannot_download_the_backup(self):
        client = self.student_client()
        response = client.get(reverse("backup"))
        self.assertEqual(response.status_code, 403)
        body = response.content.decode()
        self.assertNotIn("زياد بيتا", body)
        self.assertNotIn('"students"', body)

    def test_the_management_menu_is_absent_from_the_student_portal(self):
        client = self.student_client()
        body = client.get(reverse("student_home")).content.decode()
        self.assertNotIn("/manage/", body)
        self.assertIn(reverse("student_home"), body)


# ---------------------------------------------------------------------------
# one student's records stay theirs
# ---------------------------------------------------------------------------
class StudentIsolationTests(PortalBase):
    def test_a_student_only_ever_sees_their_own_rows(self):
        client = self.student_client(self.user_a)
        for name, args in STUDENT_GETS:
            with self.subTest(page=name):
                body = client.get(reverse(name, args=args)).content.decode()
                self.assertIn("سلمى ألفا", body)
                self.assertIn("2001", body)
                self.assertNotIn("زياد بيتا", body)
                self.assertNotIn("2002", body)
                self.assertNotIn("امتحان بيتا", body)
                self.assertNotIn("987", body)
                self.assertNotIn("مجموعة بيتا", body)

    def test_the_other_student_sees_the_other_rows(self):
        client = self.student_client(self.user_b)
        body = client.get(reverse("student_home")).content.decode()
        self.assertIn("زياد بيتا", body)
        self.assertIn("2002", body)
        self.assertNotIn("سلمى ألفا", body)
        self.assertNotIn("امتحان ألفا", body)

    def test_own_grades_and_payments_are_the_ones_shown(self):
        client = self.student_client(self.user_a)
        grades = client.get(reverse("student_grades")).content.decode()
        self.assertIn("18", grades)
        self.assertIn("امتحان ألفا", grades)
        self.assertNotIn("امتحان بيتا", grades)
        payments = client.get(reverse("student_payments")).content.decode()
        self.assertIn("400", payments)
        self.assertNotIn("987", payments)

    def test_there_is_no_url_a_student_can_edit_to_reach_another_student(self):
        client = self.student_client(self.user_a)
        attempts = [
            f"/student/{self.student_b.pk}/",
            f"/student/{self.student_b.code}/",
            f"/student/?student={self.student_b.pk}",
            f"/student/grades/?student_id={self.student_b.pk}",
            f"/student/payments/?student={self.student_b.code}",
        ]
        for url in attempts:
            with self.subTest(url=url):
                response = client.get(url)
                self.assertIn(response.status_code, (404, 200))
                if response.status_code == 200:
                    body = response.content.decode()
                    self.assertNotIn("زياد بيتا", body)
                    self.assertNotIn("987", body)
        # And the management pages that do take an id are closed to a student.
        for url in (
            f"/manage/students/{self.student_b.pk}/edit/",
            f"/manage/groups/{self.group_b.pk}/sheet/",
        ):
            with self.subTest(url=url):
                self.assertEqual(client.get(url).status_code, 403)

    def test_the_student_portal_has_no_write_endpoint(self):
        client = self.student_client()
        for name, args in STUDENT_GETS:
            with self.subTest(page=name):
                response = client.post(reverse(name, args=args), {"anything": "1"})
                self.assertEqual(response.status_code, 405)

    def test_a_student_with_no_group_still_gets_a_working_portal(self):
        student = Student.objects.create(code="2003", name="طالب من غير مجموعة", pay_type=Student.PAY_MONTH)
        user = make_student_account(student)
        client = signed_in(user, STUDENT_PASSWORD)
        for name, args in STUDENT_GETS:
            with self.subTest(page=name):
                response = client.get(reverse(name, args=args))
                self.assertEqual(response.status_code, 200)


# ---------------------------------------------------------------------------
# a manager account
# ---------------------------------------------------------------------------
class ManagerPortalTests(PortalBase):
    def test_a_manager_reaches_every_management_page(self):
        client = self.manager_client()
        pages = MANAGEMENT_GETS + [
            ("student_edit", [self.student_a.pk]),
            ("group_sheet", [self.group_a.pk]),
            ("group_edit", [self.group_a.pk]),
            ("exam_grades", [self.exam_a.pk]),
            ("group_whatsapp", [self.group_a.pk]),
            ("teacher_edit", [self.teacher.pk]),
        ]
        for name, args in pages:
            with self.subTest(page=name):
                self.assertEqual(client.get(reverse(name, args=args)).status_code, 200)

    def test_a_manager_is_sent_to_the_management_portal_not_the_student_one(self):
        client = self.manager_client()
        for name, args in STUDENT_GETS:
            with self.subTest(page=name):
                response = client.get(reverse(name, args=args))
                self.assertEqual(response.status_code, 302)
                self.assertEqual(response["Location"], reverse("dashboard"))

    def test_the_manager_menu_lists_the_student_accounts_screen(self):
        client = self.manager_client()
        body = client.get(reverse("dashboard")).content.decode()
        self.assertIn(reverse("accounts"), body)
        self.assertNotIn(reverse("student_home"), body)


# ---------------------------------------------------------------------------
# signing in
# ---------------------------------------------------------------------------
class LoginTests(PortalBase):
    def test_a_manager_signs_in_to_the_management_portal(self):
        client = Client()
        response = client.post(
            reverse("login"), {"username": self.manager.username, "password": MANAGER_PASSWORD}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("dashboard"))

    def test_a_student_signs_in_to_the_student_portal(self):
        client = Client()
        response = client.post(
            reverse("login"), {"username": self.student_a.code, "password": STUDENT_PASSWORD}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("student_home"))

    def test_a_wrong_password_does_not_sign_anyone_in(self):
        client = Client()
        response = client.post(reverse("login"), {"username": self.student_a.code, "password": "nope-nope"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "غلط")
        self.assertEqual(client.get(reverse("student_home")).status_code, 302)

    def test_a_suspended_student_is_refused(self):
        self.user_a.is_active = False
        self.user_a.save(update_fields=["is_active"])
        client = Client()
        response = client.post(reverse("login"), {"username": self.student_a.code, "password": STUDENT_PASSWORD})
        self.assertContains(response, "موقوف")

    def test_repeated_failures_are_slowed_down(self):
        client = Client()
        for _attempt in range(FAIL_LIMIT):
            client.post(reverse("login"), {"username": self.student_a.code, "password": "wrong-pass"})
        response = client.post(reverse("login"), {"username": self.student_a.code, "password": STUDENT_PASSWORD})
        self.assertContains(response, "محاولات دخول كتير")
        self.assertEqual(client.get(reverse("student_home")).status_code, 302)

    def test_a_signed_in_account_skips_the_login_page(self):
        client = self.student_client()
        response = client.get(reverse("login"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("student_home"))

    def test_the_next_parameter_only_works_inside_the_same_portal(self):
        client = Client()
        response = client.post(
            reverse("login"),
            {
                "username": self.student_a.code,
                "password": STUDENT_PASSWORD,
                "next": reverse("student_grades"),
            },
        )
        self.assertEqual(response["Location"], reverse("student_grades"))

        other = Client()
        response = other.post(
            reverse("login"),
            {
                "username": self.student_b.code,
                "password": STUDENT_PASSWORD,
                "next": reverse("students"),
            },
        )
        self.assertEqual(response["Location"], reverse("student_home"))

    def test_an_absolute_next_url_is_not_followed(self):
        client = Client()
        response = client.post(
            reverse("login"),
            {
                "username": self.student_a.code,
                "password": STUDENT_PASSWORD,
                "next": "//evil.example/collect",
            },
        )
        self.assertEqual(response["Location"], reverse("student_home"))

    def test_signing_out_ends_the_session(self):
        client = self.student_client()
        self.assertEqual(client.get(reverse("student_home")).status_code, 200)
        response = client.post(reverse("logout"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(client.get(reverse("student_home")).status_code, 302)

    def test_an_account_with_no_role_is_refused_everywhere(self):
        orphan = User.objects.create_user(username="orphan", password="Orphan!2026")
        client = signed_in(orphan, "Orphan!2026")
        self.assertEqual(client.get(reverse("dashboard")).status_code, 403)
        self.assertEqual(client.get(reverse("student_home")).status_code, 403)
        response = client.get(reverse("home"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("login"))


# ---------------------------------------------------------------------------
# first run
# ---------------------------------------------------------------------------
class FirstRunTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_a_fresh_install_asks_for_the_first_manager(self):
        self.assertEqual(User.objects.filter(is_staff=True).count(), 0)
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("setup"))
        self.assertEqual(self.client.get(reverse("login")).status_code, 302)

    def test_the_setup_page_creates_the_first_manager_and_signs_them_in(self):
        response = self.client.post(
            reverse("setup"),
            {
                "username": "admin",
                "name": "محمد",
                "password1": "FirstRun!2026",
                "password2": "FirstRun!2026",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("dashboard"))
        user = User.objects.get(username="admin")
        self.assertTrue(user.is_staff)
        self.assertEqual(user.first_name, "محمد")
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

    def test_a_weak_password_is_refused_at_setup(self):
        response = self.client.post(
            reverse("setup"),
            {"username": "admin", "password1": "123", "password2": "123"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(is_staff=True).exists())

    def test_the_setup_page_closes_once_a_manager_exists(self):
        make_manager()
        response = self.client.get(reverse("setup"))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], reverse("login"))
        response = self.client.post(
            reverse("setup"),
            {"username": "second", "password1": "Second!2026", "password2": "Second!2026"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(User.objects.filter(username="second").exists())


# ---------------------------------------------------------------------------
# student logins are managed from the app
# ---------------------------------------------------------------------------
class StudentAccountTests(PortalBase):
    def setUp(self):
        super().setUp()
        self.client = self.manager_client()

    def test_the_accounts_screen_lists_every_student_and_their_login(self):
        response = self.client.get(reverse("accounts"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "سلمى ألفا")
        self.assertContains(response, "زياد بيتا")
        self.assertContains(response, "2001")

    def test_a_login_is_created_through_the_form_and_works(self):
        student = Student.objects.create(code="2004", name="طالب جديد", group=self.group_a, pay_type=Student.PAY_MONTH)
        response = self.client.post(
            reverse("account_create"),
            {"student_id": student.pk, "username": "", "password": "Fresh!2026"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        student.refresh_from_db()
        self.assertIsNotNone(student.user)
        self.assertEqual(student.user.username, "2004")
        self.assertFalse(student.user.is_staff)

        client = Client()
        response = client.post(reverse("login"), {"username": "2004", "password": "Fresh!2026"})
        self.assertEqual(response["Location"], reverse("student_home"))
        self.assertEqual(client.get(reverse("student_home")).status_code, 200)

    def test_a_weak_or_duplicate_login_is_refused(self):
        student = Student.objects.create(code="2005", name="طالب تاني", group=self.group_a, pay_type=Student.PAY_MONTH)
        self.client.post(reverse("account_create"), {"student_id": student.pk, "password": "123"})
        student.refresh_from_db()
        self.assertIsNone(student.user)
        self.client.post(reverse("account_create"), {"student_id": student.pk, "password": "Good!2026", "username": "manager"})
        student.refresh_from_db()
        self.assertIsNone(student.user)

    def test_a_student_cannot_get_a_second_login(self):
        before = User.objects.count()
        self.client.post(
            reverse("account_create"),
            {"student_id": self.student_a.pk, "password": "Second!2026"},
        )
        self.assertEqual(User.objects.count(), before)
        self.student_a.refresh_from_db()
        self.assertEqual(self.student_a.user, self.user_a)

    def test_a_password_reset_changes_the_password_and_closes_open_sessions(self):
        open_session = self.student_client(self.user_a)
        self.assertEqual(open_session.get(reverse("student_home")).status_code, 200)

        self.client.post(
            reverse("account_password"),
            {"student_id": self.student_a.pk, "password": "Changed!2026"},
        )
        self.user_a.refresh_from_db()
        self.assertTrue(self.user_a.check_password("Changed!2026"))

        # The session that was already open is no longer accepted.
        self.assertEqual(open_session.get(reverse("student_home")).status_code, 302)

        fresh = Client()
        self.assertFalse(fresh.login(username="2001", password=STUDENT_PASSWORD))
        self.assertTrue(fresh.login(username="2001", password="Changed!2026"))

    def test_suspending_a_login_blocks_it_without_deleting_the_student(self):
        self.client.post(reverse("account_toggle"), {"student_id": self.student_b.pk})
        self.user_b.refresh_from_db()
        self.assertFalse(self.user_b.is_active)
        self.assertTrue(Student.objects.filter(pk=self.student_b.pk).exists())
        self.assertFalse(Client().login(username="2002", password=STUDENT_PASSWORD))
        self.client.post(reverse("account_toggle"), {"student_id": self.student_b.pk})
        self.user_b.refresh_from_db()
        self.assertTrue(self.user_b.is_active)

    def test_deleting_a_login_keeps_the_student_row(self):
        self.client.post(reverse("account_delete"), {"student_id": self.student_b.pk})
        self.student_b.refresh_from_db()
        self.assertIsNone(self.student_b.user)
        self.assertFalse(User.objects.filter(username="2002").exists())
        self.assertTrue(Student.objects.filter(pk=self.student_b.pk).exists())

    def test_wiping_the_data_removes_the_student_logins_and_keeps_the_manager(self):
        self.client.post(reverse("wipe"))
        self.assertFalse(User.objects.filter(student_profile__isnull=False).exists())
        self.assertEqual(User.objects.filter(is_staff=True).count(), 1)
        self.assertEqual(Student.objects.count(), 0)
        # The manager session still works after the wipe.
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)


# ---------------------------------------------------------------------------
# demo data
# ---------------------------------------------------------------------------
class DemoAccountTests(PortalBase):
    def test_the_demo_loads_student_logins_that_can_sign_in(self):
        self.client = self.manager_client()
        self.client.post(reverse("wipe"))
        self.client.post(reverse("load_demo"), follow=True)
        self.assertTrue(Center.get().demo_data)
        self.assertEqual(User.objects.filter(student_profile__isnull=False).count(), Student.objects.count())
        demo_student = Student.objects.order_by("code").first()
        client = Client()
        response = client.post(
            reverse("login"), {"username": demo_student.code, "password": DEMO_PASSWORD}
        )
        self.assertEqual(response["Location"], reverse("student_home"))
        body = client.get(reverse("student_home")).content.decode()
        self.assertIn(demo_student.name, body)
