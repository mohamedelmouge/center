"""Every page brings its stylesheet when the program itself is the web server.

`run_lan_windows.bat` runs with DEBUG off, and that is also when Django stops
answering for the files under STATIC_URL: the page still arrives, the stylesheet
does not, and the panel shows as raw HTML in his browser. These tests open the
pages he uses in that mode and then ask the server for every file each page
names, so an unstyled screen fails here instead of in front of him.
"""
import re
import shutil
import tempfile
from pathlib import Path

from django.conf import settings
from django.contrib.staticfiles import finders
from django.test import TestCase, override_settings

from center.tests.helpers import make_manager, make_student_account
from parent.models import ParentLink
from parent.tests.helpers import make_parent, make_student as make_parent_student
from student.models.student import Student

# The mode `run_lan_windows.bat` runs in: no tracebacks for phones, and the
# program hands back its own stylesheets.
LAN = {"DEBUG": False, "SERVE_STATIC_FILES": True}

# Every address a page can name a file with.
ASSET = re.compile(r'(?:href|src)="([^"]+)"')

MANAGER_PAGES = [
    "/",
    "/manage/",
    "/manage/students/",
    "/manage/groups/",
    "/manage/attendance/",
    "/manage/cards/",
    "/manage/exams/",
    "/manage/money/",
    "/manage/payments/",
    "/manage/accounts/",
    "/manage/announcements/",
    "/manage/assistants/",
    "/manage/comments/",
    "/manage/devices/",
    "/manage/parents/",
    "/manage/questions/",
    "/manage/reports/",
    "/manage/settings/",
    "/manage/settings/appearance/",
    "/manage/settings/printers/",
]

STUDENT_PAGES = [
    "/student/",
    "/student/attendance/",
    "/student/card/",
    "/student/grades/",
    "/student/payments/",
    "/student/videos/",
]

PARENT_PAGES = [
    "/parent/",
    "/parent/attendance/",
    "/parent/grades/",
    "/parent/notices/",
    "/parent/payments/",
    "/parent/videos/",
]

# What the browser is told to expect for each kind of file a page names.
CONTENT_TYPES = {".css": "text/css", ".js": "javascript", ".png": "image/png", ".svg": "image/svg+xml"}


def static_root():
    """The address the templates name, with the leading slash they get."""
    return "/" + settings.STATIC_URL.strip("/") + "/"


def media_root():
    return "/" + settings.MEDIA_URL.strip("/") + "/"


def assets_under(html, prefix):
    """Every address in the page that starts with this prefix, once each."""
    return sorted({url for url in ASSET.findall(html) if url.startswith(prefix)})


class PageAssetsMixin:
    def assert_page_and_its_files(self, path):
        """The page answers, and every file it names answers too."""
        response = self.client.get(path, follow=True)   # the dashboard is reached by a redirect
        self.assertEqual(response.status_code, 200, path)
        html = response.content.decode()
        named = assets_under(html, static_root())
        self.assertTrue(named, "%s names no stylesheet at all" % path)
        for url in named:
            name = url[len(static_root()):]
            self.assertIsNotNone(
                finders.find(name),
                "%s names %s and no static folder has it" % (path, name),
            )
            asset = self.client.get(url)
            self.assertEqual(asset.status_code, 200, "%s asks for %s" % (path, url))
            wanted = CONTENT_TYPES.get(Path(name).suffix)
            if wanted:
                self.assertIn(wanted, asset["Content-Type"], url)


@override_settings(**LAN)
class ManagerPagesInLanModeTests(PageAssetsMixin, TestCase):
    def setUp(self):
        self.manager = make_manager()
        self.client.force_login(self.manager)

    def test_every_manager_page_comes_with_its_stylesheets(self):
        for path in MANAGER_PAGES:
            with self.subTest(path=path):
                self.assert_page_and_its_files(path)

    def test_the_login_page_comes_with_its_stylesheets(self):
        self.client.logout()
        self.assert_page_and_its_files("/login/")


@override_settings(**LAN)
class FirstRunPageInLanModeTests(PageAssetsMixin, TestCase):
    """The page he sees first: no manager account yet, so /setup/ opens."""

    def test_the_setup_page_comes_with_its_stylesheets(self):
        self.assert_page_and_its_files("/setup/")


@override_settings(**LAN)
class StudentPagesInLanModeTests(PageAssetsMixin, TestCase):
    def setUp(self):
        student = Student.objects.create(name="علي", code="1001")
        self.client.force_login(make_student_account(student))

    def test_every_student_page_comes_with_its_stylesheets(self):
        for path in STUDENT_PAGES:
            with self.subTest(path=path):
                self.assert_page_and_its_files(path)


@override_settings(**LAN)
class ParentPagesInLanModeTests(PageAssetsMixin, TestCase):
    def setUp(self):
        profile = make_parent("أبو علي", "01000000001", "Parent!2026")
        ParentLink.objects.create(parent=profile, student=make_parent_student("علي", "1001"))
        self.client.force_login(profile.user)

    def test_every_parent_page_comes_with_its_stylesheets(self):
        for path in PARENT_PAGES:
            with self.subTest(path=path):
                self.assert_page_and_its_files(path)


@override_settings(**LAN)
class TheFilesThemselvesTests(TestCase):
    """The route on its own: what it hands back, and what it refuses."""

    def test_a_stylesheet_comes_back_as_css(self):
        response = self.client.get(static_root() + "center/base.css")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/css", response["Content-Type"])
        self.assertGreater(len(b"".join(response.streaming_content)), 1000)

    def test_a_script_comes_back_as_script(self):
        response = self.client.get(static_root() + "center/base.js")
        self.assertEqual(response.status_code, 200)
        self.assertIn("javascript", response["Content-Type"])

    def test_a_file_that_does_not_exist_is_a_404(self):
        self.assertEqual(self.client.get(static_root() + "center/nope.css").status_code, 404)

    def test_a_folder_is_a_404(self):
        self.assertEqual(self.client.get(static_root() + "center/").status_code, 404)

    def test_a_path_that_climbs_out_of_the_static_folders_is_a_404(self):
        for path in ("../manage.py", "../../manage.py", "center/../../manage.py"):
            with self.subTest(path=path):
                response = self.client.get(static_root() + path)
                self.assertIn(response.status_code, (400, 404))   # Django refuses it before us
                self.assertNotIn(b"DJANGO_SETTINGS_MODULE", response.content)

    def test_an_uploaded_file_comes_from_the_media_folder(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        (folder / "logo.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 40)
        with override_settings(MEDIA_ROOT=folder):
            response = self.client.get(media_root() + "logo.png")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")

    def test_a_path_that_climbs_out_of_the_media_folder_is_a_404(self):
        folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, folder, True)
        (folder.parent / "outside.txt").write_text("not for the browser", encoding="utf-8")
        with override_settings(MEDIA_ROOT=folder):
            response = self.client.get(media_root() + "../outside.txt")
        self.assertIn(response.status_code, (400, 404))
        self.assertNotIn(b"not for the browser", response.content)


@override_settings(DEBUG=False, SERVE_STATIC_FILES=False)
class TheFrontServerOwnsTheFilesTests(TestCase):
    """In production the front server hands them back; the program must not compete."""

    def test_the_program_serves_nothing(self):
        for url in (static_root() + "center/base.css", media_root() + "logo.png"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
