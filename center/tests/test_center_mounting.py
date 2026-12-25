"""A center is reached through /c/<slug>/, and an unknown one says nothing.

The rules this file protects:

* a path that names no approved center is refused, and every refusal looks the
  same - a typo, a rejected request and a made-up slug are one answer, so the
  address cannot be used to find out which centers exist;
* a path without a center prefix still works, so a single-center install is
  untouched;
* the path is split where it should be: the slug comes out, the rest is what
  the app's own urls see.
"""
from django.test import TestCase

from control.middleware import split_center
from control.models import CenterFile, CenterRequest


class SplitTests(TestCase):
    databases = {"default", "control"}

    def test_a_center_path_is_split(self):
        self.assertEqual(
            split_center("/c/nour/manage/students/"),
            ("/c/nour/manage/students/", "nour", "/manage/students/"),
        )

    def test_a_path_without_a_center_is_left_alone(self):
        self.assertEqual(split_center("/manage/"), ("/manage/", "", "/manage/"))

    def test_a_bare_prefix_is_not_a_center(self):
        self.assertEqual(split_center("/c/"), ("/c/", "", "/c/"))


class UnknownCenterTests(TestCase):
    databases = {"default", "control"}

    def test_every_unknown_slug_answers_the_same(self):
        first = self.client.get("/c/typo-000000/api/ping/")
        second = self.client.get("/c/another-111111/api/ping/")
        self.assertEqual(first.status_code, 404)
        self.assertEqual(second.status_code, 404)
        self.assertEqual(first.content, second.content)

    def test_a_rejected_request_has_no_address_of_its_own(self):
        from control import services

        row = CenterRequest.objects.create(name="سنتر", owner_name="س", phone="0100")
        services.reject(row)
        response = self.client.get("/c/seneter-000000/api/ping/")
        self.assertEqual(response.status_code, 404)
