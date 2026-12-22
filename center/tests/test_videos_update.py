"""Videos for the students, and the student app's own update check.

The rules this file protects:

* the list the students see is the center's own rows: he adds a link in the web
  portal and it is in the app, with nothing pushed to a phone;
* a hidden video is not in the list, and the list needs a student's token;
* the phone is told a new build exists and downloads it itself - the server
  never installs anything and never touches a device;
* the student slot only accepts the student app, and the manager slot only the
  manager app.
"""
import json
import tempfile
import zipfile
from pathlib import Path

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings

from center import services
from api.models.token import ApiToken
from center.models.center import Center
from groupe.models.group import Group
from student.models.student import Student
from video.models import Video
from center.tests.helpers import make_manager, make_student_account


def fake_apk(path, app_id, code, name):
    with zipfile.ZipFile(path, "w") as bundle:
        bundle.writestr("AndroidManifest.xml", b"<manifest/>")
        bundle.writestr(
            "assets/app.js",
            "var APP_ID = '%s';\nvar APP_VERSION_CODE = %d;\nvar APP_VERSION_NAME = '%s';\n"
            % (app_id, code, name),
        )
    return Path(path)


class VideoTests(TestCase):
    def setUp(self):
        Center.objects.create(name="سنتر النور", currency="ج.م")
        self.group = Group.objects.create(name="رياضيات", code="G1")
        self.student = Student.objects.create(name="علي", code="1001", group=self.group)
        user = make_student_account(self.student)
        self.token = ApiToken.objects.create(key="student-token", user=user).key
        self.manager = make_manager()
        self.client.login(username=self.manager.username, password="Manager!2026")

    def get(self, path, token=None):
        headers = {"HTTP_AUTHORIZATION": "Bearer " + token} if token else {}
        return self.client.get(path, **headers)

    def add(self, title="مراجعة الدرس الأول", url="https://youtu.be/abc123", note=""):
        return self.client.post("/manage/videos/add/", {"title": title, "url": url, "note": note})

    def test_adding_a_link_puts_it_in_the_students_list(self):
        response = self.add()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Video.objects.count(), 1)
        body = self.get("/api/videos/", token=self.token).json()
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["videos"][0]["title"], "مراجعة الدرس الأول")
        # the raw address is never handed to the app: an unlisted link is shareable
        self.assertNotIn("url", body["videos"][0])
        self.assertNotIn("youtube_id", body["videos"][0])
        self.assertIn("/play/", body["videos"][0]["play"])

    def test_a_video_needs_a_title_and_a_web_link(self):
        self.add(title="")
        self.assertEqual(Video.objects.count(), 0)
        self.add(url="ftp://example.com/x.mp4")
        self.assertEqual(Video.objects.count(), 0)

    def test_a_hidden_video_leaves_the_main_list_but_stays_for_who_had_it(self):
        self.add()
        video = Video.objects.first()
        self.client.post("/manage/videos/%d/toggle/" % video.pk)
        body = self.get("/api/videos/", token=self.token).json()
        # he was granted it before it was hidden, so it moves to the archive
        self.assertEqual(body["count"], 1)
        self.assertTrue(body["videos"][0]["archived"])

    def test_deleting_only_hides_it_and_keeps_the_row(self):
        self.add()
        video = Video.objects.first()
        self.client.post("/manage/videos/%d/delete/" % video.pk)
        self.assertEqual(Video.objects.count(), 1)
        self.assertFalse(Video.objects.get(pk=video.pk).active)

    def test_the_list_needs_a_students_token(self):
        self.add()
        self.assertEqual(self.get("/api/videos/").status_code, 401)

    def test_a_youtube_link_gets_a_picture_through_the_server(self):
        self.add(url="https://www.youtube.com/watch?v=dQw4w9WgXcQ")
        body = self.get("/api/videos/", token=self.token).json()
        # the picture is served by us, so the video id never appears in the payload
        self.assertIn("/thumb/", body["videos"][0]["thumb"])
        self.assertNotIn("dQw4w9WgXcQ", body["videos"][0]["thumb"])

    def test_a_non_youtube_link_has_no_picture(self):
        self.add(url="https://drive.google.com/file/d/xyz/view")
        body = self.get("/api/videos/", token=self.token).json()
        self.assertEqual(body["videos"][0]["thumb"], "")

    def test_the_home_screen_carries_the_newest_three(self):
        for index in range(5):
            self.add(title="فيديو %d" % index, url="https://youtu.be/v%d" % index)
        body = self.get("/api/home/", token=self.token).json()
        self.assertEqual(len(body["videos"]), 3)
        self.assertEqual(body["videos_count"], 5)
        self.assertEqual(body["videos"][0]["title"], "فيديو 4")

    def test_the_videos_page_lists_them_for_the_manager(self):
        self.add()
        response = self.client.get("/manage/videos/")
        self.assertContains(response, "مراجعة الدرس الأول")


class StudentAppReleaseTests(TestCase):
    def setUp(self):
        Center.objects.create(name="سنتر")
        self.folder = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(self.folder, ignore_errors=True))
        self.manager = make_manager()
        self.client.login(username=self.manager.username, password="Manager!2026")

    def publish(self, app_id="student", code=5, name="1.4"):
        path = fake_apk(Path(self.folder) / ("%s.apk" % app_id), app_id, code, name)
        with open(path, "rb") as handle:
            upload = SimpleUploadedFile("app.apk", handle.read(), content_type="application/vnd.android.package-archive")
        return self.client.post("/manage/settings/student-app/", {"apk": upload, "notes": ""})

    def test_nothing_published_yet(self):
        body = self.client.get("/api/student-app/latest/").json()
        self.assertEqual(body, {"published": False})

    def test_publishing_a_student_build_publishes_it(self):
        with override_settings(STUDENT_RELEASE_DIR=self.folder + "/student"):
            self.publish(code=5, name="1.4")
            info = json.loads(Path(self.folder, "student", "release.json").read_text(encoding="utf-8"))
            self.assertEqual(info["version_code"], 5)
            self.assertEqual(info["version_name"], "1.4")
            body = self.client.get("/api/student-app/latest/").json()
            self.assertTrue(body["published"])
            self.assertEqual(body["version_code"], 5)
            self.assertIn("/app/student-app.apk", body["url"])
            download = self.client.get("/app/student-app.apk")
            self.assertEqual(download.status_code, 200)

    def test_the_manager_app_is_refused_in_the_student_slot(self):
        with override_settings(STUDENT_RELEASE_DIR=self.folder + "/student"):
            self.publish(app_id="manager", code=15, name="2.4")
            self.assertFalse(Path(self.folder, "student", "release.json").exists())

    def test_an_older_build_is_refused(self):
        with override_settings(STUDENT_RELEASE_DIR=self.folder + "/student"):
            self.publish(code=6, name="1.5")
            self.publish(code=5, name="1.4")
            info = json.loads(Path(self.folder, "student", "release.json").read_text(encoding="utf-8"))
            self.assertEqual(info["version_code"], 6)

    def test_the_student_app_is_refused_in_the_manager_slot(self):
        with override_settings(MANAGER_RELEASE_DIR=self.folder + "/manager"):
            path = fake_apk(Path(self.folder) / "student.apk", "student", 9, "2.0")
            with open(path, "rb") as handle:
                upload = SimpleUploadedFile("app.apk", handle.read())
            self.client.post("/manage/settings/app/", {"apk": upload})
            self.assertFalse(Path(self.folder, "manager", "release.json").exists())
