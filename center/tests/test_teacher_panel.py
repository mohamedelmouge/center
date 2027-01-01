"""A teacher's login is made and managed from the teachers screen, not a command.

The rules this file protects:

* the panel makes the account, shows one temporary password, and the account
  has to choose its own at the first sign-in;
* the panel can reset it, stop it, end every session, and remove it without
  touching the teacher's own row;
* the teacher's phone has its own door: his classes, the next meeting and the
  month's money, and nothing else;
* a student token never reaches a teacher page, and a teacher token never
  reaches a student page.
"""
import json
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts import services as account_services
from api.models.token import ApiToken
from api.tokens import issue_token
from attendance.models.attendance import Attendance
from center.models.center import Center
from center.tests.helpers import make_manager
from groupe.models.group import Group
from groupe.models.subject import Subject
from student.models.student import Student
from teacher.models import Teacher

User = get_user_model()


class PanelBase(TestCase):
    def setUp(self):
        cache.clear()
        Center.get()
        self.manager = make_manager()
        self.client.force_login(self.manager)
        self.subject = Subject.for_name("رياضيات")
        self.teacher = Teacher.objects.create(
            name="أستاذ أحمد", subject=self.subject, phone="01000000009",
            session_pay=Decimal("50"),
        )
        self.group = Group.objects.create(name="رياضيات", teacher=self.teacher)

    def post(self, name, **kwargs):
        """Post an action and read the page it lands on, where the message shows."""
        return self.client.post(reverse(name, kwargs=kwargs), follow=True)


class PanelAccountTests(PanelBase):
    def test_the_teachers_screen_offers_an_account(self):
        response = self.client.get(reverse("teachers"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "حساب دخول")
        self.assertContains(response, "لسه مفيش حساب")

    def test_the_panel_makes_the_account_with_a_one_time_password(self):
        self.post("teacher_account_create", pk=self.teacher.pk)
        self.teacher.refresh_from_db()
        self.assertIsNotNone(self.teacher.user)
        self.assertEqual(self.teacher.user.username, f"t{self.teacher.pk}")
        self.assertTrue(account_services.needs_change(self.teacher.user))
        response = self.client.get(reverse("teachers"))
        self.assertContains(response, "كلمة سر مؤقتة")

    def test_the_account_name_can_be_chosen(self):
        self.client.post(
            reverse("teacher_account_create", kwargs={"pk": self.teacher.pk}),
            {"username": "ahmed"},
        )
        self.teacher.refresh_from_db()
        self.assertEqual(self.teacher.user.username, "ahmed")

    def test_a_name_already_taken_is_refused(self):
        User.objects.create_user(username="ahmed", password="x-pass-1234")
        self.client.post(
            reverse("teacher_account_create", kwargs={"pk": self.teacher.pk}),
            {"username": "ahmed"},
        )
        self.teacher.refresh_from_db()
        self.assertIsNone(self.teacher.user)

    def test_a_second_account_for_the_same_teacher_is_refused(self):
        self.post("teacher_account_create", pk=self.teacher.pk)
        self.teacher.refresh_from_db()
        first = self.teacher.user
        self.post("teacher_account_create", pk=self.teacher.pk)
        self.teacher.refresh_from_db()
        self.assertEqual(self.teacher.user, first)

    def test_a_reset_hands_over_a_new_temporary_password(self):
        self.post("teacher_account_create", pk=self.teacher.pk)
        self.teacher.refresh_from_db()
        user = self.teacher.user
        old = user.password
        response = self.post("teacher_account_reset", pk=self.teacher.pk)
        user.refresh_from_db()
        self.assertNotEqual(user.password, old)
        self.assertTrue(account_services.needs_change(user))
        self.assertContains(response, "كلمة سر مؤقتة")

    def test_stopping_the_account_ends_its_sessions(self):
        self.post("teacher_account_create", pk=self.teacher.pk)
        self.teacher.refresh_from_db()
        issue_token(self.teacher.user)
        self.post("teacher_account_toggle", pk=self.teacher.pk)
        self.teacher.user.refresh_from_db()
        self.assertFalse(self.teacher.user.is_active)
        self.assertFalse(ApiToken.objects.filter(user=self.teacher.user).exists())

    def test_the_panel_can_end_every_session(self):
        self.post("teacher_account_create", pk=self.teacher.pk)
        self.teacher.refresh_from_db()
        issue_token(self.teacher.user)
        self.post("teacher_account_logout", pk=self.teacher.pk)
        self.assertFalse(ApiToken.objects.filter(user=self.teacher.user).exists())

    def test_deleting_the_account_keeps_the_teacher(self):
        self.post("teacher_account_create", pk=self.teacher.pk)
        self.teacher.refresh_from_db()
        user_id = self.teacher.user_id
        self.post("teacher_account_delete", pk=self.teacher.pk)
        self.teacher.refresh_from_db()
        self.assertIsNone(self.teacher.user)
        self.assertFalse(User.objects.filter(pk=user_id).exists())
        self.assertTrue(Teacher.objects.filter(pk=self.teacher.pk).exists())

    def test_a_student_cannot_touch_a_teacher_account(self):
        student = Student.objects.create(code="1001", name="طالب", phone="0100")
        user = User.objects.create_user(username="s1", password="student-pass-1234")
        student.user = user
        student.save(update_fields=["user"])
        self.client.force_login(user)
        response = self.post("teacher_account_create", pk=self.teacher.pk)
        self.assertIn(response.status_code, (302, 403))
        self.teacher.refresh_from_db()
        self.assertIsNone(self.teacher.user)


class TeacherApiTests(PanelBase):
    def setUp(self):
        super().setUp()
        self.client.logout()
        self.post_panel = None
        from django.test import Client

        panel = Client()
        panel.force_login(self.manager)
        panel.post(reverse("teacher_account_create", kwargs={"pk": self.teacher.pk}))
        self.teacher.refresh_from_db()
        self.user = self.teacher.user
        self.raw = account_services.temporary_password()
        account_services.set_password(self.user, self.raw, must_change=True)

    def login(self, username=None, password=None):
        return self.client.post(
            "/api/teacher/login/",
            json.dumps({"username": username or self.user.username, "password": password or self.raw}),
            content_type="application/json",
        )

    def get(self, path, token=None):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
        return self.client.get(path, **headers)

    def test_the_teacher_door_takes_the_username_and_returns_his_name(self):
        response = self.login()
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertTrue(body["token"])
        self.assertEqual(body["teacher"]["name"], "أستاذ أحمد")
        self.assertTrue(body["must_change_password"])

    def test_a_wrong_password_is_refused(self):
        response = self.login(password="not-it")
        self.assertEqual(response.status_code, 401)

    def test_a_student_account_cannot_use_the_teacher_door(self):
        student = Student.objects.create(code="1001", name="طالب", phone="0100")
        user = User.objects.create_user(username="s1", password="student-pass-1234")
        student.user = user
        student.save(update_fields=["user"])
        response = self.login(username="s1", password="student-pass-1234")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "not_teacher")

    def test_his_page_shows_his_classes_and_the_month(self):
        from center import services

        student = Student.objects.create(code="1001", name="طالب", phone="0100")
        # today's own month: a fixed date here made this test fail from the next
        # month onwards
        Attendance.objects.create(student=student, group=self.group, date=services.today())
        account_services.set_password(self.user, "Teacher!2026x")
        token = issue_token(self.user)
        response = self.get("/api/teacher/", token=token)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["teacher"]["name"], "أستاذ أحمد")
        self.assertEqual([row["name"] for row in body["classes"]], [self.group.name])
        self.assertEqual(body["month"]["sessions"], 1)
        self.assertIn("50", body["month"]["due"]["label"])

    def test_a_temporary_password_blocks_his_page_until_he_changes_it(self):
        token = issue_token(self.user)
        blocked = self.get("/api/teacher/", token=token)
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.json()["code"], "must_change_password")
        changed = self.client.post(
            "/api/teacher/password/",
            json.dumps({"current": self.raw, "new": "Teacher!2026x"}),
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(changed.status_code, 200, changed.content)
        self.assertEqual(self.get("/api/teacher/", token=token).status_code, 200)

    def test_a_student_token_never_reaches_a_teacher_page(self):
        student = Student.objects.create(code="1001", name="طالب", phone="0100")
        user = User.objects.create_user(username="s1", password="student-pass-1234")
        student.user = user
        student.save(update_fields=["user"])
        token = issue_token(user)
        response = self.get("/api/teacher/", token=token)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "not_teacher")

    def test_a_teacher_token_never_reaches_a_student_page(self):
        token = issue_token(self.user)
        response = self.get("/api/home/", token=token)
        self.assertEqual(response.status_code, 403)

    def test_no_token_is_an_unauthenticated_answer(self):
        response = self.get("/api/teacher/")
        self.assertEqual(response.status_code, 401)
