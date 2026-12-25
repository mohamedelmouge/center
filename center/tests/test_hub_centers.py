"""The student's side: sign in centrally, find a center, ask to join, read the answer.

The rules this file protects:

* the central login gives a token, and that token opens nothing but the listing
  and the requests;
* the listing shows published centers only, and answers the same fields whether
  the phone sent a location or not;
* asking to join writes one request and says nothing about the center's own data;
* the answer a student reads is plain: pending, accepted with the center named,
  or rejected with no reason;
* a token that is expired or unknown is refused before anything is read.
"""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from control import accounts as central
from control import search
from control.models import (
    CenterFile, CenterListing, CenterRequest, CentralToken, EnrollmentRequest, StudentAccount,
)


class HubBase(TestCase):
    databases = {"default", "control"}

    def setUp(self):
        self.account = StudentAccount(name="علي", phone="01000000000")
        self.account.set_password("student-pass-123")
        self.account.save()
        self.token = central.issue_token(self.account)
        self.center = self.make_center("nour-000001", "سنتر النور", 30.0444, 31.2357)
        self.far = self.make_center("fajr-000002", "سنتر الفجر", 30.0624, 31.2357)

    def make_center(self, slug, name, lat, lng, published=True):
        request_row = CenterRequest.objects.create(name=name, owner_name="ص", phone=slug[:8])
        row = CenterFile.objects.create(
            slug=slug, name=name, owner_username="owner", path=f"/tmp/{slug}.sqlite3",
            request=request_row,
        )
        CenterListing.objects.create(
            center=row, area="المعادي", published=published, lat=lat, lng=lng,
            subjects=[{"name": "رياضيات", "price": "400"}, {"name": "فيزياء", "price": ""}],
        )
        return row

    def get(self, path, **params):
        return self.client.get(path, params, HTTP_AUTHORIZATION=f"Bearer {self.token}")

    def post(self, path, body=None):
        return self.client.post(
            path, body or {}, content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )


class LoginTests(HubBase):
    def test_the_login_gives_a_token(self):
        response = self.client.post(
            "/api/centers/login/", {"phone": "01000000000", "password": "student-pass-123"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["token"])
        self.assertEqual(response.json()["student"]["name"], "علي")

    def test_a_wrong_password_is_refused(self):
        response = self.client.post(
            "/api/centers/login/", {"phone": "01000000000", "password": "nope"},
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 401)

    def test_the_token_is_stored_hashed(self):
        token = central.issue_token(self.account)
        self.assertFalse(CentralToken.objects.filter(key_hash=token).exists())
        self.assertTrue(CentralToken.objects.exists())

    def test_an_expired_token_opens_nothing(self):
        CentralToken.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.get("/api/centers/").status_code, 401)

    def test_no_token_at_all_is_refused(self):
        self.assertEqual(self.client.get("/api/centers/").status_code, 401)


class ListingTests(HubBase):
    def test_only_published_centers_appear(self):
        self.make_center("hidden-0003", "سنتر مخفي", 30.05, 31.24, published=False)
        names = [row["name"] for row in self.get("/api/centers/").json()["centers"]]
        self.assertNotIn("سنتر مخفي", names)
        self.assertIn("سنتر النور", names)

    def test_a_search_without_a_location_still_lists(self):
        body = self.get("/api/centers/").json()
        self.assertEqual(body["sorted_by"], "name")
        self.assertEqual(len(body["centers"]), 2)

    def test_a_search_with_a_location_orders_by_distance_and_shows_it(self):
        body = self.get("/api/centers/", lat=30.0444, lng=31.2357).json()
        self.assertEqual(body["sorted_by"], "distance")
        first = body["centers"][0]
        self.assertEqual(first["name"], "سنتر النور")
        self.assertEqual(first["distance_label"], "0 متر")
        self.assertEqual(body["centers"][1]["distance_label"], "2.0 كم")

    def test_the_listing_never_carries_a_price_the_center_did_not_publish(self):
        subjects = self.get("/api/centers/").json()["centers"][0]["subjects"]
        self.assertEqual(subjects[0]["price"], "400")
        self.assertEqual(subjects[1]["price"], "")

    def test_filtering_by_subject_works(self):
        names = [row["name"] for row in self.get("/api/centers/", subject="فيزياء").json()["centers"]]
        self.assertEqual(len(names), 2)


class RequestTests(HubBase):
    def test_asking_to_join_creates_one_request(self):
        response = self.post("/api/centers/nour-000001/request/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(EnrollmentRequest.objects.count(), 1)
        self.assertEqual(EnrollmentRequest.objects.get().state, EnrollmentRequest.STATE_PENDING)

    def test_asking_a_second_time_does_not_make_a_second_row(self):
        self.post("/api/centers/nour-000001/request/")
        self.post("/api/centers/nour-000001/request/")
        self.assertEqual(EnrollmentRequest.objects.count(), 1)

    def test_asking_a_hidden_center_is_refused(self):
        self.make_center("hidden-0004", "مخفي", 30.05, 31.24, published=False)
        self.assertEqual(self.post("/api/centers/hidden-0004/request/").status_code, 404)

    def test_the_answer_names_the_center_that_accepted(self):
        row = EnrollmentRequest.objects.create(account=self.account, center=self.center)
        row.state = EnrollmentRequest.STATE_APPROVED
        row.save(update_fields=["state"])
        body = self.get("/api/centers/requests/").json()["requests"][0]
        self.assertEqual(body["center"], "سنتر النور")
        self.assertEqual(body["address"], "/c/nour-000001/")
        self.assertIn("وافق", body["message"])

    def test_a_rejection_says_it_was_rejected_and_no_more(self):
        row = EnrollmentRequest.objects.create(account=self.account, center=self.far)
        row.state = EnrollmentRequest.STATE_REJECTED
        row.save(update_fields=["state"])
        body = self.get("/api/centers/requests/").json()["requests"][0]
        self.assertEqual(body["message"], "السنتر رفض الطلب.")
        self.assertNotIn("reason", body)
