"""The settings page lists the phones that called, and can target one."""
import json
import shutil
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from api.models.token import ApiToken
from api.models.device import Device

User = get_user_model()


class DeviceListTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="m", password="Manager!2026", is_staff=True)
        self.token = ApiToken.objects.create(key="t", user=self.manager).key
        self.folder = Path(tempfile.mkdtemp())
        (self.folder / "manager-app.apk").write_bytes(b"PK fake")
        (self.folder / "release.json").write_text(
            json.dumps({"version_code": 11, "version_name": "2.0", "sha256": "x"}), encoding="utf-8"
        )
        self.settings_override = override_settings(MANAGER_RELEASE_DIR=str(self.folder))
        self.settings_override.enable()

    def tearDown(self):
        self.settings_override.disable()
        shutil.rmtree(self.folder, ignore_errors=True)

    def snapshot(self, **params):
        query = "&".join("%s=%s" % (k, v) for k, v in params.items())
        return self.client.get(
            "/api/manage/sync/?%s" % query, HTTP_AUTHORIZATION="Bearer " + self.token
        ).json()

    def test_a_phone_that_calls_is_remembered_with_its_version(self):
        self.snapshot(device="phone-a", device_name="موبايل الاستقبال", version_code=10, version_name="1.9", pending=2)
        row = Device.objects.get(key="phone-a")
        self.assertEqual(row.name, "موبايل الاستقبال")
        self.assertEqual(row.version_code, 10)
        self.assertEqual(row.pending, 2)

    def test_the_settings_page_lists_it(self):
        self.snapshot(device="phone-a", device_name="موبايل الاستقبال", version_name="1.9")
        self.client.force_login(self.manager)
        body = self.client.get("/manage/settings/").content.decode()
        self.assertIn("موبايل الاستقبال", body)
        self.assertIn("ابعتله التحديث", body)

    def test_targeting_one_phone_tells_that_phone_and_no_other(self):
        self.snapshot(device="phone-a", device_name="A")
        self.snapshot(device="phone-b", device_name="B")
        self.client.force_login(self.manager)
        row = Device.objects.get(key="phone-a")
        self.client.post("/manage/devices/%s/target/" % row.pk)
        told = self.client.get("/api/app/latest/?device=phone-a").json()
        other = self.client.get("/api/app/latest/?device=phone-b").json()
        self.assertTrue(told["targeted"])
        self.assertFalse(other["targeted"])

    def test_a_phone_that_never_comes_back_is_still_listed_and_marked_silent(self):
        self.snapshot(device="gone", device_name="موبايل قديم")
        self.client.force_login(self.manager)
        row = Device.objects.get(key="gone")
        self.client.post("/manage/devices/%s/target/" % row.pk)
        body = self.client.get("/manage/settings/").content.decode()
        self.assertIn("موبايل قديم", body)   # still there, with its last seen time
        # it has not called since, so nothing was delivered; the row keeps the ask
        self.assertIsNotNone(Device.objects.get(key="gone").update_asked_at)


class InstallLinkTests(TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        (self.folder / "manager-app.apk").write_bytes(b"PK fake")
        (self.folder / "release.json").write_text(
            json.dumps({"version_code": 11, "version_name": "2.0", "sha256": "x"}), encoding="utf-8"
        )
        self.settings_override = override_settings(MANAGER_RELEASE_DIR=str(self.folder))
        self.settings_override.enable()
        self.manager = User.objects.create_user(username="m2", password="Manager!2026", is_staff=True)

    def tearDown(self):
        self.settings_override.disable()
        shutil.rmtree(self.folder, ignore_errors=True)

    def test_the_settings_page_shows_the_install_link_and_version(self):
        self.client.force_login(self.manager)
        body = self.client.get("/manage/settings/").content.decode()
        self.assertIn("/app/manager-app.apk", body)
        self.assertIn("2.0", body)
        self.assertIn("تحميل التطبيق على جهاز جديد", body)

    def test_a_phone_with_no_app_and_no_login_can_download_it(self):
        response = self.client.get("/app/manager-app.apk")
        self.assertEqual(response.status_code, 200)
