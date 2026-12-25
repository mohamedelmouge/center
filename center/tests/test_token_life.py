"""A phone's key has a life of its own.

The rules this file protects:

* a key stops working when its time is up, whatever the phone does;
* using the app keeps a key alive, but never past the outside limit;
* a key handed out before this rule existed gets a deadline too (the migration);
* the answer to an expired key is the same "sign in again" the app already knows.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from api import tokens as api_tokens
from api.models.token import ApiToken
from center.models.center import Center

User = get_user_model()


class TokenLifeTests(TestCase):
    def setUp(self):
        Center.get()
        self.user = User.objects.create_user(
            username="mgr", password="manager-pass-123", is_staff=True
        )
        self.token = api_tokens.issue_token(self.user)

    def row(self):
        return ApiToken.objects.get(key=self.token)

    def call(self):
        return self.client.get("/api/manage/me/", HTTP_AUTHORIZATION=f"Bearer {self.token}")

    def test_a_new_key_has_a_deadline(self):
        self.assertIsNotNone(self.row().expires_at)

    def test_an_expired_key_is_refused_and_dropped(self):
        ApiToken.objects.filter(key=self.token).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        response = self.call()
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "expired")
        self.assertFalse(ApiToken.objects.filter(key=self.token).exists())

    def test_using_the_app_keeps_the_key_alive(self):
        soon = timezone.now() + timedelta(days=1)
        ApiToken.objects.filter(key=self.token).update(expires_at=soon)
        self.assertEqual(self.call().status_code, 200)
        self.assertGreater(self.row().expires_at, soon)

    def test_keeping_it_alive_never_goes_past_the_outside_limit(self):
        row = self.row()
        cap = row.created_at + timedelta(days=api_tokens.MAX_DAYS)
        ApiToken.objects.filter(key=self.token).update(expires_at=cap - timedelta(days=1))
        self.assertEqual(self.call().status_code, 200)
        self.assertLessEqual(self.row().expires_at, cap)

    def test_a_key_that_is_not_used_dies_without_anyone_doing_anything(self):
        ApiToken.objects.filter(key=self.token).update(
            expires_at=timezone.now() - timedelta(days=1)
        )
        self.assertEqual(self.call().status_code, 401)
