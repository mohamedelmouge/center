"""A temporary password opens one screen only, and a reset is handed over by hand.

The rules this file protects:

* a password the manager generated has to be replaced before anything else works;
* the reset gives the manager a readable one-time password and closes every
  session that was open with the old one;
* changing your own password needs the current one and a strong enough new one;
* after the change the account works normally again.
"""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from accounts import services as account_services
from api.tokens import issue_token
from center.models.center import Center

User = get_user_model()


class PasswordRuleTests(TestCase):
    def setUp(self):
        cache.clear()
        Center.get()
        self.manager = User.objects.create_user(
            username="mgr", password="manager-pass-123", is_staff=True
        )
        self.assistant = User.objects.create_user(
            username="asst", password="assistant-pass-123"
        )
        from assistant.models.assistant import Assistant

        Assistant.objects.create(user=self.assistant)

    def token_for(self, user):
        return issue_token(user)

    def get(self, path, token):
        return self.client.get(path, HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_a_temporary_password_opens_only_the_change_screen(self):
        raw = account_services.reset_password(self.assistant, given_by=self.manager)
        token = self.token_for(self.assistant)
        blocked = self.get("/api/manage/home/", token)
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.json()["code"], "must_change_password")
        change = self.client.post(
            "/api/manage/password/",
            {"current": raw, "new": "a-new-strong-pass-987"},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(change.status_code, 200)
        self.assertEqual(self.get("/api/manage/home/", token).status_code, 200)

    def test_the_reset_hands_over_a_readable_password_and_closes_old_sessions(self):
        old = self.token_for(self.assistant)
        raw = account_services.reset_password(self.assistant, given_by=self.manager)
        self.assertGreaterEqual(len(raw), 6)
        self.assertEqual(self.get("/api/manage/home/", old).status_code, 401)
        self.assertTrue(self.assistant.check_password(raw))
        self.assertTrue(account_services.needs_change(self.assistant))

    def test_a_wrong_current_password_changes_nothing(self):
        token = self.token_for(self.assistant)
        response = self.client.post(
            "/api/manage/password/",
            {"current": "not-it", "new": "a-new-strong-pass-987"},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, 400)
        self.assertTrue(self.assistant.check_password("assistant-pass-123"))

    def test_a_weak_new_password_is_refused(self):
        token = self.token_for(self.assistant)
        response = self.client.post(
            "/api/manage/password/",
            {"current": "assistant-pass-123", "new": "123"},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {token}",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "weak_password")
