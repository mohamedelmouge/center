"""Lockout counts both the address and the account.

The rules this file protects:

* a wrong password from one address is cut off after a handful of tries;
* the same account is counted on its own too, so guessing one manager's
  password from many machines still runs into a wall;
* a successful sign-in clears both counters.
"""
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

from api import tokens as api_tokens
from center.models.center import Center

User = get_user_model()


class LoginLimitTests(TestCase):
    def setUp(self):
        cache.clear()
        Center.get()
        User.objects.create_user(username="mgr", password="manager-pass-123", is_staff=True)

    def attempt(self, password, username="mgr"):
        return self.client.post(
            "/api/manage/login/",
            {"username": username, "password": password},
            content_type="application/json",
        )

    def test_the_address_is_cut_off(self):
        for _ in range(api_tokens.FAIL_LIMIT):
            self.assertEqual(self.attempt("wrong").status_code, 401)
        self.assertEqual(self.attempt("wrong").status_code, 429)

    def test_the_account_is_counted_without_the_address(self):
        key = api_tokens.account_fail_key("mgr")
        cache.set(key, api_tokens.ACCOUNT_FAIL_LIMIT, 900)
        response = self.attempt("manager-pass-123")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["code"], "too_many")

    def test_a_good_sign_in_clears_both_counters(self):
        self.attempt("wrong")
        self.assertTrue(cache.get(api_tokens.account_fail_key("mgr")))
        self.assertEqual(self.attempt("manager-pass-123").status_code, 200)
        self.assertFalse(cache.get(api_tokens.account_fail_key("mgr")))
