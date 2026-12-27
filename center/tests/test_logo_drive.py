"""The logo's trip: server, then Drive, then only the link is left behind.

The three paths that matter are here. A working Drive leaves the database
holding a Drive link and nothing on this machine. A Drive that is not set up,
or that fails halfway, leaves the logo on the server and says why. A second
upload takes the first one off Drive, so no orphan is left on either side.
"""
import io
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.conf import settings
from django.test import TestCase
from django.test import override_settings
from PIL import Image

from center.models.center import Center
from center.theme import drive
from center.theme import logo as theme_logo


def png_bytes(size=(120, 120), colour=(40, 70, 120)):
    buffer = io.BytesIO()
    Image.new("RGB", size, colour).save(buffer, format="PNG")
    return buffer.getvalue()


def upload(name="logo.png", size=(120, 120)):
    return SimpleUploadedFile(name, png_bytes(size), content_type="image/png")


class FakeDrive:
    """A Drive that answers the way the real one does, and remembers what it was asked."""

    def __init__(self, fail_on=None):
        self.files = {}
        self.deleted = []
        self.uploaded = []
        self.fail_on = fail_on
        self.next_id = 0

    def status(self):
        return True, ""

    def upload(self, name, data, mime="image/png"):
        if self.fail_on and self.fail_on in name:
            raise RuntimeError("500 backend error")
        self.next_id += 1
        file_id = "drive-%d" % self.next_id
        self.files[file_id] = (name, data)
        self.uploaded.append(name)
        return {"id": file_id, "link": "https://lh3.googleusercontent.com/d/%s=w512" % file_id}

    def delete(self, file_id):
        self.deleted.append(file_id)
        self.files.pop(file_id, None)
        return True

    def link(self, file_id, width=512):
        return "https://lh3.googleusercontent.com/d/%s=w%d" % (file_id, width)

    def fetch(self, url, timeout=None):
        return b""


class LogoDriveTests(TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp()
        self.override = override_settings(MEDIA_ROOT=self.folder, MEDIA_URL="media/")
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.center = Center.get()
        self.drive = FakeDrive()
        patcher = mock.patch.multiple(
            "center.theme.logo.drive",
            status=self.drive.status,
            upload=self.drive.upload,
            delete=self.drive.delete,
            link=self.drive.link,
            readable=drive.readable,
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def server_files(self):
        folder = Path(self.folder) / "logo"
        return sorted(path.name for path in folder.glob("*")) if folder.exists() else []

    # --- the path that works -------------------------------------------------

    def test_a_logo_goes_to_drive_and_the_server_copy_is_deleted(self):
        problems = theme_logo.save(self.center, upload(size=(800, 800)))
        self.assertEqual(problems, [])
        self.center.refresh_from_db()
        self.assertEqual(len(self.drive.uploaded), 2)
        self.assertEqual(self.center.logo_drive_small_id, "drive-1")
        self.assertEqual(self.center.logo_drive_large_id, "drive-2")
        self.assertIn("lh3.googleusercontent.com", self.center.logo_drive_large_url)
        self.assertIsNotNone(self.center.logo_drive_saved_at)
        self.assertEqual(self.center.logo_drive_error, "")
        # the temporary copies are gone from this machine
        self.assertEqual(self.server_files(), [])
        self.assertEqual(self.center.logo_small_name, "")
        self.assertEqual(self.center.logo_large_name, "")

    def test_the_screens_read_the_link_that_was_stored(self):
        theme_logo.save(self.center, upload())
        self.center.refresh_from_db()
        urls = theme_logo.urls(self.center)
        self.assertEqual(urls["large"], self.center.logo_drive_large_url)
        self.assertEqual(urls["small"], self.center.logo_drive_small_url)

    def test_the_two_sizes_that_reach_drive_are_the_two_sizes_the_screens_need(self):
        theme_logo.save(self.center, upload(size=(800, 800)))
        sizes = {}
        for name, (file_name, data) in self.drive.files.items():
            image = Image.open(io.BytesIO(data))
            sizes[file_name] = max(image.size)
        self.assertLessEqual(sizes["center-1-small.png"], theme_logo.SMALL)
        self.assertLessEqual(sizes["center-1-large.png"], theme_logo.LARGE)

    def test_the_file_on_drive_is_named_after_the_center_not_the_upload(self):
        theme_logo.save(self.center, upload(name="../../etc/passwd.png"))
        self.assertEqual(sorted(self.drive.uploaded), ["center-1-large.png", "center-1-small.png"])
        self.assertEqual(self.server_files(), [])

    # --- the paths that keep the upload working ------------------------------

    def test_without_drive_the_logo_stays_on_the_server_and_says_why(self):
        with mock.patch.multiple(
            "center.theme.logo.drive",
            status=lambda: (False, drive.NO_KEY),
        ):
            problems = theme_logo.save(self.center, upload())
        self.assertEqual(problems, [])
        self.center.refresh_from_db()
        self.assertEqual(self.center.logo_drive_error, drive.NO_KEY)
        self.assertTrue(self.center.logo_large_name.endswith("-large.png"))
        self.assertEqual(len(self.server_files()), 2)
        urls = theme_logo.urls(self.center)
        self.assertTrue(urls["large"].startswith(settings.MEDIA_URL + "logo/"))

    def test_a_drive_that_fails_halfway_takes_its_own_file_back(self):
        self.drive.fail_on = "large"
        theme_logo.save(self.center, upload())
        self.center.refresh_from_db()
        # the small file that did go up was removed again, so Drive holds nothing
        self.assertEqual(self.drive.files, {})
        self.assertEqual(self.drive.deleted, ["drive-1"])
        self.assertTrue(self.center.logo_drive_error)
        self.assertEqual(self.center.logo_drive_large_id, "")
        # and the logo is still usable from this machine
        self.assertEqual(len(self.server_files()), 2)
        self.assertTrue(theme_logo.urls(self.center)["large"].startswith(settings.MEDIA_URL + "logo/"))

    def test_the_manager_screen_says_where_the_logo_is(self):
        manager = get_user_model().objects.create_user("mgr", password="Manager!2026")
        manager.is_staff = True
        manager.save()
        self.client.force_login(manager)
        with mock.patch.multiple("center.theme.logo.drive", status=lambda: (False, drive.NO_KEY)):
            theme_logo.save(self.center, upload())
            response = self.client.get("/manage/settings/appearance/")
        self.assertContains(response, "اللوجو على السيرفر بس")
        self.assertContains(response, "drive-service-account.json")

    # --- replacing and removing ----------------------------------------------

    def test_a_second_upload_removes_the_first_from_drive(self):
        theme_logo.save(self.center, upload())
        self.center.refresh_from_db()
        first = {self.center.logo_drive_small_id, self.center.logo_drive_large_id}
        theme_logo.save(self.center, upload(size=(200, 200)))
        self.center.refresh_from_db()
        second = {self.center.logo_drive_small_id, self.center.logo_drive_large_id}
        self.assertNotEqual(first, second)
        self.assertEqual(set(self.drive.deleted), first)
        self.assertEqual(set(self.drive.files), second)
        self.assertEqual(self.server_files(), [])

    def test_a_second_upload_while_drive_is_down_leaves_nothing_behind(self):
        theme_logo.save(self.center, upload())
        self.center.refresh_from_db()
        first = {self.center.logo_drive_small_id, self.center.logo_drive_large_id}
        with mock.patch.multiple("center.theme.logo.drive", status=lambda: (False, drive.NO_KEY)):
            theme_logo.save(self.center, upload(size=(200, 200)))
        self.center.refresh_from_db()
        # the old Drive copy is gone, because nothing points at it any more
        self.assertEqual(set(self.drive.deleted), first)
        self.assertEqual(self.drive.files, {})
        self.assertEqual(self.center.logo_drive_large_id, "")
        # the new logo is on this machine and the screens use it
        self.assertEqual(len(self.server_files()), 2)
        self.assertTrue(theme_logo.urls(self.center)["large"].startswith(settings.MEDIA_URL + "logo/"))

    def test_removing_the_logo_deletes_it_from_drive_and_here(self):
        theme_logo.save(self.center, upload())
        self.center.refresh_from_db()
        ids = {self.center.logo_drive_small_id, self.center.logo_drive_large_id}
        theme_logo.remove(self.center)
        self.center.refresh_from_db()
        self.assertEqual(set(self.drive.deleted), ids)
        self.assertEqual(self.drive.files, {})
        self.assertEqual(self.server_files(), [])
        self.assertIsNone(theme_logo.urls(self.center))

    def test_a_file_that_is_not_an_image_never_reaches_drive(self):
        bad = SimpleUploadedFile("logo.png", b"not an image at all", content_type="image/png")
        self.assertTrue(theme_logo.problems(bad))
        self.assertEqual(self.drive.uploaded, [])


class DriveStatusTests(TestCase):
    """The reasons a machine cannot upload, said in a way a manager can act on."""

    def test_without_the_google_library_it_says_what_to_install(self):
        with mock.patch("center.theme.drive._installed", return_value=False):
            ready, reason = drive.status()
        self.assertFalse(ready)
        self.assertIn("requirements-drive.txt", reason)

    def test_without_a_key_it_names_the_file(self):
        with mock.patch("center.theme.drive._installed", return_value=True):
            with override_settings(CENTER_DRIVE={"credentials": "", "folder_id": "folder-1"}):
                with mock.patch("center.theme.drive.credentials_path", return_value=None):
                    ready, reason = drive.status()
        self.assertFalse(ready)
        self.assertEqual(reason, drive.NO_KEY)

    def test_without_a_folder_it_says_which_setting_is_missing(self):
        with mock.patch("center.theme.drive._installed", return_value=True):
            with override_settings(CENTER_DRIVE={"credentials": "key.json", "folder_id": ""}):
                ready, reason = drive.status()
        self.assertFalse(ready)
        self.assertEqual(reason, drive.NO_FOLDER)


class DriveCallTests(TestCase):
    """The calls this program makes to Drive, pinned so a library upgrade cannot change them."""

    def setUp(self):
        self.info = {"client_email": "logo@project.iam.gserviceaccount.com", "private_key": "key"}
        override = override_settings(CENTER_DRIVE={"credentials": "{}", "folder_id": "folder-1"})
        override.enable()
        self.addCleanup(override.disable)

    @unittest.skipUnless(drive._installed(), "the Google library is an optional install")
    def test_one_upload_names_its_folder_and_makes_the_file_readable(self):
        asked = {}

        class Files:
            def create(self, body, media_body, fields):
                asked["body"] = body
                asked["media"] = media_body
                asked["fields"] = fields
                return self

            def execute(self):
                return {"id": "file-9"}

        class Permissions:
            def create(self, fileId, body, fields):
                asked["permission"] = (fileId, body)
                return self

            def execute(self):
                return {"id": "perm-1"}

        class Service:
            def files(self):
                return Files()

            def permissions(self):
                return Permissions()

        with mock.patch("center.theme.drive._service", return_value=Service()):
            with mock.patch("center.theme.drive.credentials_info", return_value=self.info):
                got = drive.upload("center-1-small.png", b"png-bytes")

        self.assertEqual(got["id"], "file-9")
        self.assertEqual(got["link"], "https://lh3.googleusercontent.com/d/file-9=w512")
        self.assertEqual(asked["body"], {"name": "center-1-small.png", "parents": ["folder-1"]})
        self.assertEqual(asked["permission"], ("file-9", {"role": "reader", "type": "anyone"}))

    @unittest.skipUnless(drive._installed(), "the Google library is an optional install")
    def test_a_file_that_is_already_gone_counts_as_deleted(self):
        class Gone(Exception):
            resp = type("Resp", (), {"status": 404})()

        class Files:
            def delete(self, fileId):
                return self

            def execute(self):
                raise Gone("not found")

        class Service:
            def files(self):
                return Files()

        with mock.patch("center.theme.drive._service", return_value=Service()):
            self.assertTrue(drive.delete("file-9"))
