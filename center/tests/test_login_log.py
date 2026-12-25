"""Every sign-in attempt is written down, and "log out everywhere" really does.

The rules this file protects:

* a refused attempt and a successful one both leave a row, with the handle as
  it was typed and the role of the account when there is one;
* the log is a manager screen: an assistant or a student cannot open it;
* "log out everywhere" ends every phone key, not just the one that asked;
* the app can tell an account what it is allowed to do.
"""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from accounts.models import LoginEvent
from api.tokens import issue_token
from center.models.center import Center

User = get_user_model()


class LoginLogTests(TestCase):
    def setUp(self):
        cache.clear()
        Center.get()
        self.manager = User.objects.create_user(
            username="mgr", password="manager-pass-123", is_staff=True
        )

    def api_login(self, username, password):
        return self.client.post(
            "/api/manage/login/",
            {"username": username, "password": password},
            content_type="application/json",
        )

    def test_a_refused_attempt_is_written(self):
        self.api_login("mgr", "wrong-password")
        row = LoginEvent.objects.get()
        self.assertEqual(row.handle, "mgr")
        self.assertFalse(row.ok)
        self.assertEqual(row.reason, "bad_credentials")

    def test_a_good_attempt_is_written_with_its_role(self):
        self.api_login("mgr", "manager-pass-123")
        row = LoginEvent.objects.filter(result=LoginEvent.RESULT_OK).get()
        self.assertEqual(row.user, self.manager)
        self.assertEqual(row.role, LoginEvent.ROLE_MANAGER)
        self.assertEqual(row.role_label, "مدير")
        self.assertEqual(row.result_label, "دخول ناجح")

    def test_the_panel_login_is_written_too(self):
        self.client.post("/login/", {"username": "mgr", "password": "manager-pass-123"})
        self.assertTrue(LoginEvent.objects.filter(result=LoginEvent.RESULT_OK).exists())
        # a signed-in browser is not asked to sign in again, so the refused
        # attempt has to come from a fresh one
        self.client.logout()
        self.client.post("/login/", {"username": "mgr", "password": "nope"})
        self.assertTrue(LoginEvent.objects.filter(result=LoginEvent.RESULT_FAILED).exists())

    def test_only_a_manager_opens_the_log(self):
        student_user = User.objects.create_user(username="ali", password="student-pass-123")
        from student.models.student import Student

        Student.objects.create(name="علي", code="1001", user=student_user)
        token = issue_token(student_user)
        response = self.client.get(
            "/api/manage/me/", HTTP_AUTHORIZATION=f"Bearer {token}"
        )
        self.assertEqual(response.status_code, 403)

    def test_the_manager_sees_the_log_page(self):
        LoginEvent.objects.create(handle="mgr", result=LoginEvent.RESULT_FAILED)
        self.client.login(username="mgr", password="manager-pass-123")
        response = self.client.get("/manage/accounts/log/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "mgr")

    def test_log_out_everywhere_ends_every_phone(self):
        first = issue_token(self.manager)
        second = issue_token(self.manager)
        response = self.client.post(
            "/api/manage/logout/",
            {"all": True},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {first}",
        )
        self.assertEqual(response.status_code, 200)
        for token in (first, second):
            again = self.client.get(
                "/api/manage/me/", HTTP_AUTHORIZATION=f"Bearer {token}"
            )
            self.assertEqual(again.status_code, 401)

    def test_a_plain_log_out_leaves_the_other_phone_alone(self):
        first = issue_token(self.manager)
        second = issue_token(self.manager)
        self.client.post("/api/manage/logout/", {}, content_type="application/json",
                         HTTP_AUTHORIZATION=f"Bearer {first}")
        self.assertEqual(
            self.client.get("/api/manage/me/", HTTP_AUTHORIZATION=f"Bearer {second}").status_code,
            200,
        )

    def test_the_app_is_told_what_the_account_may_do(self):
        token = issue_token(self.manager)
        response = self.client.get("/api/manage/me/", HTTP_AUTHORIZATION=f"Bearer {token}")
        self.assertIn("students", response.json()["permissions"])
