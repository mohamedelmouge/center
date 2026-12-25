"""One student account across centers, and a request that creates nothing until a center says yes.

The rules this file protects:

* the central account hashes its password the same way the rest of the program
  does, and never stores it in clear;
* the public listing answers only what a center published - never a student,
  never a price the center kept to itself;
* asking to join writes one row in the control file and nothing in the center;
* one link per account per center, and a second request for the same center is
  refused rather than duplicated;
* a rejected request tells the student it was rejected, with no reason attached.
"""
from django.test import TestCase

from control.models import CenterFile, CenterListing, CenterRequest, EnrollmentRequest, StudentAccount


class CentralAccountTests(TestCase):
    databases = {"default", "control"}

    def test_the_password_is_hashed(self):
        account = StudentAccount(name="علي", phone="01000000000")
        account.set_password("a-strong-pass-123")
        account.save()
        account.refresh_from_db()
        self.assertNotEqual(account.password, "a-strong-pass-123")
        # a Django hash (algorithm$salt$digest); the test settings pick a fast
        # algorithm, the real settings pick PBKDF2-SHA256 with a million rounds
        self.assertEqual(account.password.count("$"), 2)
        self.assertTrue(account.check_password("a-strong-pass-123"))
        self.assertFalse(account.check_password("wrong"))

    def test_two_accounts_cannot_share_a_phone(self):
        StudentAccount.objects.create(name="علي", phone="01000000000", password="x")
        from django.db import IntegrityError

        with self.assertRaises(IntegrityError):
            StudentAccount.objects.create(name="منى", phone="01000000000", password="y")


class ListingAndRequestTests(TestCase):
    databases = {"default", "control"}

    def setUp(self):
        self.request_row = CenterRequest.objects.create(
            name="سنتر النور", owner_name="محمد", phone="01111111111"
        )
        self.center = CenterFile.objects.create(
            slug="nour-abc123", name="سنتر النور", owner_username="owner",
            path="/tmp/none.sqlite3", request=self.request_row,
        )
        self.account = StudentAccount(name="علي", phone="01000000000")
        self.account.set_password("a-strong-pass-123")
        self.account.save()

    def test_a_listing_is_display_data_only(self):
        CenterListing.objects.create(
            center=self.center, area="المعادي", published=True,
            subjects=[{"name": "رياضيات", "price": "400"}],
        )
        listing = CenterListing.objects.get()
        self.assertEqual(listing.subjects[0]["name"], "رياضيات")
        # the listing model has no field that could hold a student or a payment
        field_names = {field.name for field in CenterListing._meta.fields}
        self.assertEqual(
            field_names,
            {"id", "center", "area", "subjects", "published", "updated_at",
             "lat", "lng", "h3_cell"},
        )

    def test_asking_to_join_creates_nothing_in_the_center(self):
        row = EnrollmentRequest.objects.create(account=self.account, center=self.center)
        self.assertEqual(row.state, EnrollmentRequest.STATE_PENDING)
        self.assertIsNone(row.student_id)

    def test_one_link_per_account_and_center(self):
        from django.db import IntegrityError

        EnrollmentRequest.objects.create(account=self.account, center=self.center)
        with self.assertRaises(IntegrityError):
            EnrollmentRequest.objects.create(account=self.account, center=self.center)

    def test_the_same_account_may_ask_two_different_centers(self):
        other_request = CenterRequest.objects.create(
            name="سنتر الفجر", owner_name="س", phone="01222222222"
        )
        other = CenterFile.objects.create(
            slug="fajr-def456", name="سنتر الفجر", owner_username="owner2",
            path="/tmp/none2.sqlite3", request=other_request,
        )
        EnrollmentRequest.objects.create(account=self.account, center=self.center)
        EnrollmentRequest.objects.create(account=self.account, center=other)
        self.assertEqual(EnrollmentRequest.objects.filter(account=self.account).count(), 2)

    def test_a_rejection_carries_no_reason(self):
        row = EnrollmentRequest.objects.create(account=self.account, center=self.center)
        row.state = EnrollmentRequest.STATE_REJECTED
        row.save(update_fields=["state"])
        row.refresh_from_db()
        self.assertEqual(row.state, EnrollmentRequest.STATE_REJECTED)
        # there is no field that could hold a reason, by design
        self.assertNotIn("reason", {field.name for field in EnrollmentRequest._meta.fields})
