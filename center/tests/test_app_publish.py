"""Publishing the APK from the settings page, no file copying."""
import io
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

User = get_user_model()


def build_apk(code=9, name="1.8"):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as bundle:
        bundle.writestr("AndroidManifest.xml", "<manifest/>")
        bundle.writestr("assets/app.js", "var APP_VERSION_CODE = %d;\nvar APP_VERSION_NAME = '%s';\n" % (code, name))
    return buffer.getvalue()


class AppPublishTests(TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.manager = User.objects.create_user(username="m", password="Manager!2026", is_staff=True)
        self.client.force_login(self.manager)

    def tearDown(self):
        shutil.rmtree(self.folder, ignore_errors=True)

    def publish(self, payload, notes=""):
        return self.client.post(
            "/manage/settings/app/",
            {"apk": SimpleUploadedFile("app.apk", payload, content_type="application/vnd.android.package-archive"),
             "notes": notes},
        )

    def test_a_good_upload_is_published_with_its_own_version_and_hash(self):
        with override_settings(MANAGER_RELEASE_DIR=str(self.folder)):
            self.assertEqual(self.publish(build_apk(9, "1.8"), "أول نسخة").status_code, 302)
            info = json.loads((self.folder / "release.json").read_text(encoding="utf-8"))
            self.assertEqual(info["version_code"], 9)
            self.assertEqual(info["version_name"], "1.8")
            self.assertEqual(info["notes"], "أول نسخة")
            self.assertEqual(len(info["sha256"]), 64)
            self.assertTrue((self.folder / "manager-app.apk").exists())
            latest = self.client.get("/api/app/latest/").json()
            self.assertEqual(latest["version_name"], "1.8")

    def test_a_file_that_is_not_the_app_is_refused(self):
        with override_settings(MANAGER_RELEASE_DIR=str(self.folder)):
            self.publish(b"just some bytes")
            self.assertFalse((self.folder / "release.json").exists())

    def test_an_older_version_is_refused(self):
        with override_settings(MANAGER_RELEASE_DIR=str(self.folder)):
            self.publish(build_apk(9, "1.8"))
            before = (self.folder / "release.json").read_text(encoding="utf-8")
            self.publish(build_apk(8, "1.7"))
            self.assertEqual((self.folder / "release.json").read_text(encoding="utf-8"), before)

    def test_a_signed_out_visitor_cannot_publish(self):
        self.client.logout()
        with override_settings(MANAGER_RELEASE_DIR=str(self.folder)):
            response = self.publish(build_apk(10, "1.9"))
            self.assertIn(response.status_code, (302, 403))
            self.assertFalse((self.folder / "release.json").exists())
