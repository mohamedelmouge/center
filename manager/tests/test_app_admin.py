"""The manager app covers the whole day's work: devices, announcements, parents,
money, settings and publishing — nothing daily needs the web panel."""
import json
from decimal import Decimal

from django.test import TestCase

from announcement.models import Announcement
from api.models.device import STATUS_APPROVED as DEVICE_APPROVED
from api.models.device import STATUS_REVOKED as DEVICE_REVOKED
from api.models.device import Device
from api.models.token import ApiToken
from api.tokens import issue_token
from center.models.center import Center
from center.models.stage import Stage
from center.tests.helpers import make_manager
from groupe.models.group import Group
from parent.models import ParentLink, ParentProfile
from parent.tests.helpers import  make_student


class ManagerAppBase(TestCase):
    def setUp(self):
        Center.get()
        self.stage = Stage.objects.create(name="ثانوي")
        self.group = Group.objects.create(name="مجموعة أ", code="G1", stage=self.stage, monthly_fee=Decimal("500"))
        self.student = make_student("علي", "1001", self.group)
        self.manager = make_manager()
        self.token = issue_token(self.manager)

    def get(self, path):
        return self.client.get(path, HTTP_AUTHORIZATION=f"Bearer {self.token}")

    def post(self, path, payload):
        return self.client.post(path, data=json.dumps(payload), content_type="application/json",
                                HTTP_AUTHORIZATION=f"Bearer {self.token}")


class DeviceAdminTests(ManagerAppBase):
    def test_the_manager_sees_and_approves_a_pending_phone(self):
        Device.objects.create(key="phone-9", name="موبايل", platform="android")
        listing = self.get("/api/manage/devices/").json()
        self.assertEqual(listing["pending"], 1)
        device_id = listing["rows"][0]["id"]
        response = self.post("/api/manage/devices/approve/", {"id": device_id})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Device.objects.get(key="phone-9").status, DEVICE_APPROVED)

    def test_revoking_from_the_app_kills_the_tokens(self):
        device = Device.objects.create(key="phone-8", status="approved")
        token = issue_token(self.manager, device)
        self.post("/api/manage/devices/revoke/", {"id": device.pk})
        self.assertEqual(Device.objects.get(pk=device.pk).status, DEVICE_REVOKED)
        self.assertFalse(ApiToken.objects.filter(key=token).exists())


class AnnouncementAdminTests(ManagerAppBase):
    def test_writing_and_publishing_from_the_app(self):
        response = self.post(
            "/api/manage/announcements/save/",
            {"title": "امتحان", "body": "السبت", "audience": "center", "publish": True},
        )
        self.assertEqual(response.status_code, 200)
        row = Announcement.objects.get(title="امتحان")
        self.assertEqual(row.status, Announcement.STATUS_PUBLISHED)

    def test_scheduling_and_stopping(self):
        response = self.post(
            "/api/manage/announcements/save/",
            {"title": "بكرة", "audience": "center", "publish_at": "2030-01-01T10:00:00", "publish": True},
        )
        self.assertEqual(response.status_code, 200)
        row = Announcement.objects.get(title="بكرة")
        self.assertIsNotNone(row.publish_at)
        self.post("/api/manage/announcements/stop/", {"id": row.pk})
        self.assertEqual(Announcement.objects.get(pk=row.pk).status, Announcement.STATUS_STOPPED)

    def test_a_title_is_required(self):
        self.assertEqual(self.post("/api/manage/announcements/save/", {"body": "x"}).status_code, 400)


class ParentAdminTests(ManagerAppBase):
    def test_creating_a_parent_account_and_linking_a_student(self):
        response = self.post("/api/manage/parents/account/", {"phone": "01000000009", "password": "Parent!2026", "name": "أب"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(ParentProfile.objects.filter(phone="01000000009").exists())
        response = self.post("/api/manage/parents/link/", {"student": "1001", "phone": "01000000009"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ParentLink.objects.count(), 1)

    def test_linking_a_phone_with_no_account_says_so(self):
        response = self.post("/api/manage/parents/link/", {"student": "1001", "phone": "01000000000"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()["code"], "no_parent")


class MoneyAdminTests(ManagerAppBase):
    def test_adding_an_expense_shows_in_the_month(self):
        response = self.post("/api/manage/money/expense/", {"title": "كهربا", "amount": "250"})
        self.assertEqual(response.status_code, 200)
        body = self.get("/api/manage/money/").json()
        self.assertEqual(Decimal(body["expenses"]["total"]), Decimal("250"))

    def test_a_bad_amount_is_refused(self):
        self.assertEqual(self.post("/api/manage/money/expense/", {"title": "x", "amount": "abc"}).status_code, 400)


class SettingsAdminTests(ManagerAppBase):
    def test_reading_and_saving_the_center(self):
        body = self.get("/api/manage/settings/").json()
        self.assertIn("center", body)
        response = self.post("/api/manage/settings/save/", {"name": "سنتر النور"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Center.get().name, "سنتر النور")

    def test_adding_a_stage(self):
        response = self.post("/api/manage/settings/stage/", {"name": "إعدادي"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Stage.objects.filter(name="إعدادي").exists())

    def test_wipe_needs_the_confirmation_word(self):
        self.assertEqual(self.post("/api/manage/settings/wipe/", {}).status_code, 400)
        self.assertEqual(self.post("/api/manage/settings/wipe/", {"confirm": "امسح"}).status_code, 200)


class ReleaseTests(ManagerAppBase):
    def test_nothing_published_yet(self):
        body = self.get("/api/manage/releases/").json()
        self.assertFalse(body["manager"]["published"])
        self.assertFalse(body["student"]["published"])

    def test_an_unknown_app_is_refused(self):
        self.assertEqual(self.post("/api/manage/releases/publish/", {"app": "other"}).status_code, 400)
