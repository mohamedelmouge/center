"""The permissions round from the outside review: what was real, and what proves it.

R-02  the referer a failed form returns to is this server's own page, or the
      dashboard - never an address the page that posted could choose.
R-03  one account can be more than one thing; the portal guard asks for the row
      that portal needs instead of a single role name.
R-04  a profile getter catches the missing row and nothing else, so a database
      error is not quietly read as "this account has no role".
R-05  a permission string is what the app shows; the endpoint decides.
R-06  an assistant's list carries no group filter, and it still gets nothing
      from a class he does not work on - and no money figure at all.
Plus the three points it called safe by inspection: the guards fail closed, an
unknown center answers the same way every time, and the center a request is
mounted on is cleared even when the view raises.
"""
import json
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import Client, RequestFactory, TestCase

from assistant.models.assistant import Assistant
from center.access import guards
from center.access.roles import role_of, student_profile
from center.tests.test_manager_api import ManagerApiBase
from control import current
from control.middleware import CenterMiddleware
from control.models import CenterFile, CenterRequest
from parent.models import ParentLink, ParentProfile
from student.models.student import Student
from teacher.models import Teacher

User = get_user_model()


class BackToTests(ManagerApiBase):
    """R-02. A failed form goes back to a page of this server, or the dashboard."""

    def failed_view(self, referer):
        request = RequestFactory().post("/manage/money/expense/add/")
        request.user = self.manager
        if referer is not None:
            request.META["HTTP_REFERER"] = referer
        with mock.patch("center.access.guards.messages.error"):

            def boom(request):
                raise RuntimeError("view failed")

            return guards.guarded(boom)(request)

    def test_the_page_that_sent_the_form_is_where_it_goes_back(self):
        response = self.failed_view("/manage/money/")
        self.assertEqual(response["Location"], "/manage/money/")

    def test_another_site_in_the_referer_is_not_followed(self):
        response = self.failed_view("https://evil.example/collect")
        self.assertEqual(response["Location"], "/manage/")

    def test_a_protocol_relative_address_is_not_followed(self):
        response = self.failed_view("//evil.example/manage/")
        self.assertEqual(response["Location"], "/manage/")

    def test_a_script_target_is_not_followed(self):
        response = self.failed_view("javascript:alert(1)")
        self.assertEqual(response["Location"], "/manage/")

    def test_this_servers_own_full_address_is_followed_as_a_path(self):
        response = self.failed_view("http://testserver/manage/payments/?month=2026-12")
        self.assertEqual(response["Location"], "/manage/payments/?month=2026-12")

    def test_no_referer_goes_to_the_dashboard(self):
        response = self.failed_view(None)
        self.assertEqual(response["Location"], "/manage/")


class TwoThingsAtOnceTests(TestCase):
    """R-03. An account with two rows reaches both portals it holds."""

    def setUp(self):
        from center.models.center import Center

        Center.objects.update_or_create(pk=1, defaults={"name": "سنتر", "currency": "ج.م"})
        self.student_group = None

    def account(self, username):
        return User.objects.create_user(username=username, password="pass-1234")

    def test_a_student_who_is_also_a_parent_reaches_both_portals(self):
        user = self.account("both")
        student = Student.objects.create(code="2001", name="طالب", group=None)
        student.user = user
        student.save(update_fields=["user"])
        profile = ParentProfile.objects.create(user=user)
        ParentLink.objects.create(parent=profile, student=student)
        # the single role name still answers one thing, and that is fine
        self.assertEqual(role_of(user), "parent")
        client = Client()
        client.force_login(user)
        self.assertEqual(client.get("/student/").status_code, 200)
        self.assertEqual(client.get("/parent/").status_code, 200)

    def test_a_teacher_who_is_also_a_parent_reaches_both_portals(self):
        user = self.account("teacher-parent")
        teacher = Teacher.objects.create(name="أ. سامي", subject="رياضة")
        teacher.user = user
        teacher.save()
        profile = ParentProfile.objects.create(user=user)
        child = Student.objects.create(code="2002", name="ابن", group=None)
        ParentLink.objects.create(parent=profile, student=child)
        client = Client()
        client.force_login(user)
        self.assertEqual(client.get("/teacher/").status_code, 200)
        self.assertEqual(client.get("/parent/").status_code, 200)

    def test_a_manager_is_still_sent_to_his_own_portal(self):
        user = self.account("mgr")
        user.is_staff = True
        user.save(update_fields=["is_staff"])
        client = Client()
        client.force_login(user)
        self.assertEqual(client.get("/student/").status_code, 302)
        self.assertEqual(client.get("/student/")["Location"], "/manage/")

    def test_an_account_with_no_row_is_still_refused(self):
        user = self.account("nobody")
        client = Client()
        client.force_login(user)
        self.assertEqual(client.get("/student/").status_code, 403)
        self.assertEqual(client.get("/teacher/").status_code, 403)


class ProfileGetterTests(TestCase):
    """R-04. Only a missing row is swallowed."""

    def test_a_missing_row_reads_as_none(self):
        user = User.objects.create_user(username="plain", password="pass-1234")
        self.assertIsNone(student_profile(user))

    def test_a_database_error_is_not_swallowed(self):
        user = User.objects.create_user(username="plain2", password="pass-1234")

        def broken(self):
            raise ValueError("the database went away")

        with mock.patch.object(User, "student_profile", new=property(broken)):
            with self.assertRaises(ValueError):
                student_profile(user)


class PermissionIsDisplayTests(ManagerApiBase):
    """R-05. The list is what the app shows; the endpoint is what decides."""

    def test_the_managers_list_holds_his_screens(self):
        from accounts import services as account_services

        self.assertIn("money", account_services.permissions_for(self.manager))

    def test_a_permission_string_grants_nothing_without_the_token(self):
        response = self.get("/api/manage/payments/")
        self.assertEqual(response.status_code, 401)

    def test_a_students_list_holds_no_management_screen(self):
        from accounts import services as account_services

        rows = account_services.permissions_for(self.student_month.user)
        self.assertNotIn("money", rows)
        self.assertNotIn("payments", rows)

    def test_a_students_token_is_refused_by_every_money_screen(self):
        token = self.student_token()
        for path in ("/api/manage/payments/", "/api/manage/money/", "/api/manage/students/"):
            self.assertEqual(self.get(path, token=token).status_code, 403, path)

    def test_a_teacher_gets_no_permission_list(self):
        # nothing reads it for a teacher; the value is empty on purpose and the
        # decision about what a teacher may do is not made here
        from accounts import services as account_services

        user = User.objects.create_user(username="teacher-p", password="pass-1234")
        Teacher.objects.create(name="أ. سامي", subject="رياضة", user=user)
        self.assertEqual(account_services.permissions_for(user), [])


class AssistantScopeTests(ManagerApiBase):
    """R-06. The assistant's list has no group filter, and he still gets nothing."""

    def setUp(self):
        super().setUp()
        self.assistant_user = User.objects.create_user(username="assist", password="pass-1234")
        self.assistant = Assistant.objects.create(user=self.assistant_user)
        self.assistant.groups.set([self.group])
        from api.models import ApiToken

        self.assistant_token = ApiToken.objects.get_or_create(
            key="assistant-token", defaults={"user": self.assistant_user}
        )[0].key

    def assistant_get(self, path):
        return self.get(path, token=self.assistant_token)

    def test_his_students_list_holds_only_his_classes(self):
        body = self.assistant_get("/api/manage/students/").json()
        codes = {row["code"] for row in body["rows"]}
        self.assertIn("1001", codes)
        self.assertNotIn("1003", codes)

    def test_an_unassigned_group_id_returns_no_rows(self):
        body = self.assistant_get(f"/api/manage/students/?group={self.other_group.pk}").json()
        self.assertEqual(body["rows"], [])

    def test_another_classes_student_is_refused(self):
        response = self.assistant_get(f"/api/manage/students/{self.student_other.pk}/")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "assistant_scope")

    def test_no_money_figure_comes_back(self):
        for path in ("/api/manage/students/", f"/api/manage/students/{self.student_month.pk}/"):
            body = self.assistant_get(path).content.decode("utf-8")
            self.assertNotIn("amount", body, path)
            self.assertNotIn("collected", body, path)
            self.assertNotIn("paid_total", body, path)

    def test_the_screens_that_are_not_his_are_refused(self):
        for path in ("/api/manage/payments/", "/api/manage/money/"):
            response = self.assistant_get(path)
            self.assertEqual(response.status_code, 403, path)
            self.assertEqual(response.json()["code"], "assistant_forbidden")


class FailsClosedTests(TestCase):
    """Safe by inspection: proved by test instead of assumed."""

    def setUp(self):
        from center.models.center import Center

        Center.objects.update_or_create(pk=1, defaults={"name": "سنتر", "currency": "ج.م"})

    def test_an_account_with_no_role_reaches_nothing(self):
        user = User.objects.create_user(username="nobody2", password="pass-1234")
        client = Client()
        client.force_login(user)
        for path in ("/manage/", "/manage/payments/", "/student/", "/teacher/", "/parent/"):
            self.assertEqual(client.get(path).status_code, 403, path)

    def test_an_unknown_role_is_refused_rather_than_allowed(self):
        user = User.objects.create_user(username="odd", password="pass-1234")
        self.assertIsNone(role_of(user))
        from accounts import services as account_services

        self.assertEqual(account_services.permissions_for(user), [])


class UnknownCenterTests(TestCase):
    """Safe by inspection: every unknown center answers the same way."""

    databases = {"default", "control"}

    def test_two_unknown_slugs_answer_identically(self):
        first = self.client.get("/c/typo-000000/manage/")
        second = self.client.get("/c/other-111111/manage/")
        self.assertEqual(first.status_code, 404)
        self.assertEqual(first.content, second.content)


class CenterContextClearedTests(TestCase):
    """Safe by inspection: the center is cleared even when the view raises."""

    databases = {"default", "control"}

    def test_a_failed_request_does_not_leave_the_center_mounted(self):
        asked = CenterRequest.objects.create(name="سنتر", owner_name="س", phone="0100")
        CenterFile.objects.create(
            slug="nour-000000",
            name="سنتر",
            owner_username="mgr",
            path="/tmp/nour-000000.sqlite3",
            request=asked,
        )

        def boom(request):
            raise RuntimeError("the view failed")

        middleware = CenterMiddleware(boom)
        request = RequestFactory().get("/c/nour-000000/manage/")
        # the file itself is not opened here: registering a database alias for
        # the test would outlive it, and what is being proved is the clearing
        with mock.patch("control.services._register"):
            with self.assertRaises(RuntimeError):
                middleware(request)
        self.assertIsNone(current.get_alias())
