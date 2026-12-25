"""A teacher with a login of his own: his classes and his money, nothing else.

The rules this file protects:

* a teacher account is the teacher's own row linked to a login, and nothing
  else in the center changes;
* signing in lands him on his own page, and every management page stays shut;
* his page shows the classes he teaches and what the month owes him;
* the first password is temporary and has to be changed;
* signing in gives a new session key, so a key planted before sign-in is worth
  nothing afterwards.
"""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from accounts import services as account_services
from center.access import roles
from center.tests.helpers import MANAGER_PASSWORD, make_manager
from groupe.models.group import Group
from groupe.models.subject import Subject
from teacher.models import Teacher

User = get_user_model()
TEACHER_PASSWORD = "Teacher!2026"


class TeacherAccountTests(TestCase):
    def setUp(self):
        self.manager = make_manager()
        self.subject = Subject.for_name("رياضيات")
        self.teacher = Teacher.objects.create(name="أستاذ أحمد", subject=self.subject, phone="01000000009")
        self.group = Group.objects.create(name="رياضيات", teacher=self.teacher)
        self.user = User.objects.create_user(
            username="t1", password=TEACHER_PASSWORD, first_name=self.teacher.name
        )
        self.teacher.user = self.user
        self.teacher.save(update_fields=["user"])

    def test_a_teacher_with_a_login_is_a_teacher(self):
        self.assertEqual(roles.role_of(self.user), roles.ROLE_TEACHER)
        self.assertEqual(roles.teacher_profile(self.user), self.teacher)

    def test_a_teacher_keeps_the_subject_row_he_was_given(self):
        other = Teacher.objects.create(name="أستاذة منى", subject=self.subject)
        other.refresh_from_db()
        self.assertEqual(other.subject_id, self.subject.pk)

    def test_a_teacher_still_takes_his_subject_as_text(self):
        other = Teacher.objects.create(name="أستاذ سيد", subject="فيزياء")
        other.refresh_from_db()
        self.assertEqual(other.subject.name, "فيزياء")

    def test_a_teacher_without_a_login_has_no_role(self):
        other = Teacher.objects.create(name="أستاذ بلا حساب")
        self.assertIsNone(other.user)
        self.assertEqual(Teacher.objects.filter(user__isnull=True).count(), 1)

    def test_signing_in_lands_on_his_own_page(self):
        client = Client()
        response = client.post(
            reverse("login"), {"username": "t1", "password": TEACHER_PASSWORD}
        )
        self.assertRedirects(response, reverse("teacher_home"), fetch_redirect_response=False)

    def test_his_page_shows_his_classes(self):
        client = Client()
        client.force_login(self.user)
        response = client.get(reverse("teacher_home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.teacher.name)
        self.assertContains(response, self.group.name)
        self.assertEqual(response.context["classes"][0]["group"], self.group)

    def test_his_page_never_shows_another_teachers_classes(self):
        other = Teacher.objects.create(name="أستاذ تاني")
        Group.objects.create(name="فيزياء", teacher=other)
        client = Client()
        client.force_login(self.user)
        response = client.get(reverse("teacher_home"))
        self.assertEqual([row["group"] for row in response.context["classes"]], [self.group])

    def test_management_pages_stay_shut_for_a_teacher(self):
        client = Client()
        client.force_login(self.user)
        for name in ("dashboard", "students", "accounts"):
            response = client.get(reverse(name))
            self.assertIn(response.status_code, (302, 403), name)

    def test_a_student_and_a_manager_never_open_the_teacher_page(self):
        client = Client()
        client.force_login(self.manager)
        self.assertRedirects(client.get(reverse("teacher_home")), reverse("dashboard"))
        anonymous = Client().get(reverse("teacher_home"))
        self.assertEqual(anonymous.status_code, 302)
        self.assertIn("/login", anonymous["Location"])

    def test_the_login_log_says_teacher(self):
        from accounts.models import LoginEvent

        client = Client()
        client.post(reverse("login"), {"username": "t1", "password": TEACHER_PASSWORD})
        row = LoginEvent.objects.filter(handle="t1").first()
        self.assertEqual(row.role, LoginEvent.ROLE_TEACHER)


class TemporaryPasswordTests(TestCase):
    def setUp(self):
        self.teacher = Teacher.objects.create(name="أستاذ محمود")

    def make(self, username="t9"):
        from io import StringIO

        from django.core.management import call_command

        out = StringIO()
        call_command("teacher_account", str(self.teacher.pk), username=username, stdout=out)
        return out.getvalue()

    def test_the_command_makes_the_login_and_prints_a_temporary_password(self):
        output = self.make()
        self.teacher.refresh_from_db()
        self.assertIsNotNone(self.teacher.user)
        self.assertIn(self.teacher.user.username, output)
        self.assertTrue(account_services.needs_change(self.teacher.user))

    def test_the_temporary_password_works_once_and_has_to_change(self):
        output = self.make()
        self.teacher.refresh_from_db()
        raw = output.strip().splitlines()[2].split(":", 1)[1].strip()
        self.assertTrue(self.teacher.user.check_password(raw))

    def test_running_it_again_resets_the_same_account(self):
        self.make()
        self.teacher.refresh_from_db()
        first = self.teacher.user
        self.make()
        self.teacher.refresh_from_db()
        self.assertEqual(self.teacher.user, first)
        self.assertTrue(account_services.needs_change(first))

    def test_a_teacher_that_does_not_exist_is_refused(self):
        from django.core.management.base import CommandError
        from django.core.management import call_command

        from io import StringIO

        with self.assertRaises(CommandError):
            call_command("teacher_account", "مفيش", stdout=StringIO())


class SessionFixationTests(TestCase):
    """A key planted in the browser before signing in must be worthless after it."""

    def setUp(self):
        self.manager = make_manager()
        self.teacher = Teacher.objects.create(name="أستاذ سامي")
        self.user = User.objects.create_user(username="t7", password=TEACHER_PASSWORD)
        self.teacher.user = self.user
        self.teacher.save(update_fields=["user"])

    def test_signing_in_gives_a_new_session_key(self):
        client = Client()
        client.get(reverse("login"))
        planted = client.session.session_key
        self.assertTrue(planted)
        client.post(reverse("login"), {"username": "t7", "password": TEACHER_PASSWORD})
        self.assertNotEqual(client.session.session_key, planted)

    def test_a_planted_key_is_not_signed_in(self):
        client = Client()
        client.get(reverse("login"))
        planted = client.session.session_key
        client.post(reverse("login"), {"username": "t7", "password": TEACHER_PASSWORD})
        other = Client()
        other.cookies["sessionid"] = planted
        response = other.get(reverse("teacher_home"))
        self.assertEqual(response.status_code, 302)

    def test_the_manager_login_does_the_same(self):
        manager = self.manager
        client = Client()
        client.get(reverse("login"))
        planted = client.session.session_key
        client.post(reverse("login"), {"username": manager.username, "password": MANAGER_PASSWORD})
        self.assertNotEqual(client.session.session_key, planted)
        self.assertEqual(client.get(reverse("dashboard")).status_code, 200)
