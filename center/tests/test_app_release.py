"""The server hands out the app itself, so nobody has to send an APK in chat."""
import json
import shutil
import tempfile
from pathlib import Path

from django.test import TestCase, override_settings


class AppReleaseTests(TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        (self.folder / "manager-app.apk").write_bytes(b"PK\x03\x04 fake apk bytes")
        (self.folder / "release.json").write_text(
            json.dumps({"version_code": 9, "version_name": "1.8", "sha256": "abc123", "notes": "إشعارات"}),
            encoding="utf-8",
        )

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def test_the_app_is_told_what_the_newest_version_is(self):
        with override_settings(MANAGER_RELEASE_DIR=str(self.folder)):
            body = self.client.get("/api/app/latest/").json()
        self.assertTrue(body["published"])
        self.assertEqual(body["version_code"], 9)
        self.assertEqual(body["version_name"], "1.8")
        self.assertEqual(body["sha256"], "abc123")
        self.assertIn("/app/manager-app.apk", body["url"])

    def test_the_apk_itself_can_be_downloaded(self):
        with override_settings(MANAGER_RELEASE_DIR=str(self.folder)):
            response = self.client.get("/app/manager-app.apk")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(b"".join(response.streaming_content), b"PK\x03\x04 fake apk bytes")

    def test_nothing_published_is_said_plainly_not_a_crash(self):
        empty = Path(tempfile.mkdtemp())
        try:
            with override_settings(MANAGER_RELEASE_DIR=str(empty)):
                body = self.client.get("/api/app/latest/").json()
                self.assertFalse(body["published"])
                self.assertEqual(self.client.get("/app/manager-app.apk").status_code, 404)
        finally:
            shutil.rmtree(empty, ignore_errors=True)
