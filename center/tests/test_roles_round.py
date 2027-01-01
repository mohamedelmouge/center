"""The roles round: two rows on one account, who may be a manager, and the parent door.

1. Two profiles on one account can be created through the real flow, on purpose:
   the manager approves each link. Nothing refuses the second one, and nothing
   needs to - each surface keeps its own limits - but the test says so out loud.
2. No path that a manager, a student or a parent can reach sets is_staff. The
   first-manager page is the only one that did, and it is closed once a manager
   exists, now inside the same transaction that writes the row.
3. The parent pages are protected by ``parent/access.py`` (not the shared guards
   module), on every page and every phone endpoint.
4. ``guarded`` no longer turns a refusal into a redirect.
"""
import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import Client, RequestFactory, TestCase

from accounts.models import AccountRequest
from assistant.models.assistant import Assistant
from center.access import guards
from center.access.roles import role_of
from center.models.center import Center
from center.models.stage import Stage
from center.tests.test_manager_api import ManagerApiBase
from center.tests.test_serving import PARENT_PAGES
from groupe.models.group import Group
from groupe.models.subject import Subject
from parent.models import ParentProfile
from student.models.student import Student
from teacher.models import Teacher

User = get_user_model()


class TwoRowsOnOneAccountTests(ManagerApiBase):
    """1. The manager approves each link, and each surface keeps its own limits."""

    def approve(self, user, role, target=""):
        row = AccountRequest.objects.create(user=user, role=role, target=target)
        client = Client()
        client.force_login(self.manager)
        return client.post(f"/manage/requests/{row.pk}/approve/")

    def test_an_account_approved_as_a_student_and_then_as_an_assistant_holds_both(self):
        student = self.student_session
        user = User.objects.create_user(username="dual", password="pass-1234")
        self.approve(user, AccountRequest.ROLE_STUDENT, target=student.code)
        self.approve(user, AccountRequest.ROLE_ASSISTANT)
        student.refresh_from_db()
        self.assertEqual(student.user_id, user.pk)
        self.assertTrue(Assistant.objects.filter(user=user).exists())
        # the single role name answers one thing; the guards ask for the row
        self.assertEqual(role_of(user), "assistant")

    def test_the_assistant_side_of_a_two_row_account_is_still_limited(self):
        from api.models import ApiToken

        user = User.objects.create_user(username="dual2", password="pass-1234")
        assistant = Assistant.objects.create(user=user)
        assistant.groups.set([self.group])
        token = ApiToken.objects.get_or_create(key="dual2-token", defaults={"user": user})[0].key
        # a class he does not have, and a screen that is not his
        response = self.client.get(
            f"/api/manage/students/{self.student_other.pk}/",
            HTTP_AUTHORIZATION="Bearer %s" % token,
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "assistant_scope")
        money = self.client.get("/api/manage/money/", HTTP_AUTHORIZATION="Bearer %s" % token)
        self.assertEqual(money.status_code, 403)

    def test_a_second_link_of_the_same_kind_is_refused(self):
        user = User.objects.create_user(username="dual3", password="pass-1234")
        Assistant.objects.create(user=user)
        self.approve(user, AccountRequest.ROLE_ASSISTANT)
        self.assertEqual(Assistant.objects.filter(user=user).count(), 1)

    def test_no_approval_hands_out_management(self):
        student = self.student_session
        user = User.objects.create_user(username="dual4", password="pass-1234")
        teacher = Teacher.objects.create(name="أ. سامي", subject="رياضة")
        self.approve(user, AccountRequest.ROLE_STUDENT, target=student.code)
        self.approve(user, AccountRequest.ROLE_TEACHER, target=teacher.name)
        self.approve(user, AccountRequest.ROLE_ASSISTANT)
        user.refresh_from_db()
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertNotEqual(role_of(user), "manager")


class NoPathToManagerTests(TestCase):
    """2. The only doors to is_staff are the command line and the first-manager page."""

    def setUp(self):
        Center.objects.update_or_create(pk=1, defaults={"name": "سنتر", "currency": "ج.م"})

    def test_the_first_manager_page_makes_one_manager(self):
        response = self.client.post(
            "/setup/",
            {"username": "boss", "password1": "Manager!2026x", "password2": "Manager!2026x"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(User.objects.filter(is_staff=True).count(), 1)

    def test_the_first_manager_page_is_closed_once_one_exists(self):
        User.objects.create_user(username="boss", password="pass-1234", is_staff=True)
        self.client.post(
            "/setup/",
            {"username": "second", "password1": "Manager!2026x", "password2": "Manager!2026x"},
        )
        self.assertFalse(User.objects.filter(username="second").exists())

    def test_two_setup_pages_at_once_do_not_make_two_managers(self):
        from center.auth import views as auth_views

        # the gate at the top of the page says "nobody yet", and by the time the
        # row is written somebody else has been made
        calls = {"n": 0}

        def racing():
            calls["n"] += 1
            if calls["n"] == 1:
                return False
            return True

        with mock.patch.object(auth_views, "_any_manager_exists", side_effect=racing):
            self.client.post(
                "/setup/",
                {"username": "late", "password1": "Manager!2026x", "password2": "Manager!2026x"},
            )
        self.assertFalse(User.objects.filter(username="late").exists())

    def test_a_parent_account_is_not_management(self):
        from manager.parents import views as parent_views  # noqa: F401 - the flow lives here

        user = User.objects.create_user(username="p1", password="pass-1234")
        ParentProfile.objects.create(user=user, phone="0100")
        user.refresh_from_db()
        self.assertFalse(user.is_staff)
        self.assertEqual(role_of(user), "parent")


class ParentDoorTests(ManagerApiBase):
    """3. Every parent page and endpoint refuses everyone who is not a parent."""

    def test_every_parent_page_refuses_a_student_account(self):
        client = Client()
        client.force_login(self.student_month.user)
        for path in PARENT_PAGES:
            response = client.get(path)
            self.assertEqual(response.status_code, 403, path)

    def test_every_parent_page_sends_a_signed_out_visitor_to_the_login(self):
        for path in PARENT_PAGES:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 302, path)
            self.assertIn("/login/", response["Location"], path)

    def test_every_parent_endpoint_refuses_a_student_token(self):
        token = self.student_token()
        for path in (
            "/api/parent/children/",
            "/api/parent/home/",
            "/api/parent/attendance/",
            "/api/parent/payments/",
            "/api/parent/grades/",
            "/api/parent/notices/",
            "/api/parent/comments/",
            "/api/parent/videos/",
        ):
            response = self.get(path, token=token)
            self.assertEqual(response.status_code, 403, path)
            self.assertEqual(response.json()["code"], "not_parent", path)

    def test_a_parent_reaches_their_own_page(self):
        user = User.objects.create_user(username="par", password="pass-1234")
        profile = ParentProfile.objects.create(user=user, phone="0100")
        from parent.models import ParentLink

        ParentLink.objects.create(parent=profile, student=self.student_month)
        client = Client()
        client.force_login(user)
        self.assertEqual(client.get("/parent/").status_code, 200)


class RefusalIsNotARedirectTests(TestCase):
    """4. guarded() lets a refusal through instead of answering with a redirect."""

    def test_a_permission_refusal_is_not_swallowed(self):
        request = RequestFactory().post("/manage/money/expense/add/")
        request.META["HTTP_REFERER"] = "/manage/money/"

        def refusing(request):
            raise PermissionDenied("not yours")

        with mock.patch("center.access.guards.messages.error"):
            with self.assertRaises(PermissionDenied):
                guards.guarded(refusing)(request)

    def test_a_404_is_not_swallowed(self):
        from django.http import Http404

        request = RequestFactory().get("/manage/money/")

        def missing(request):
            raise Http404("gone")

        with self.assertRaises(Http404):
            guards.guarded(missing)(request)


class OneParentGetterTests(TestCase):
    """The parent door uses the one profile getter, and it catches only the missing row."""

    def test_the_parent_door_has_no_second_copy_of_the_getter(self):
        from parent import access

        from center.access import roles

        self.assertIs(access.parent_profile, roles.parent_profile)

    def test_a_database_error_is_not_read_as_no_parent(self):
        from parent.access import parent_profile

        user = User.objects.create_user(username="p2", password="pass-1234")

        def broken(self):
            raise ValueError("the database went away")

        with mock.patch.object(User, "parent_profile", new=property(broken)):
            with self.assertRaises(ValueError):
                parent_profile(user)
