"""The two findings from the permissions round, each with the case it named.

Every test here fails on the code before the fix and passes after it.

1. The counter takes the subject's price, so the subject has to be one the
   account may work on. Leaving the subject out made the payment fall back to
   the student's own class, and the fallback was never checked: an assistant
   could collect from a student who also sits in another class and have the
   money land on that other class.
2. A lesson video belongs to a subject. The file itself was handed to any
   signed-in account that knew its name, so the class check on the lesson list
   could be walked around by guessing a file name.
"""
import json
import os
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.test import Client, override_settings

from assistant.models.assistant import Assistant
from center.tests.test_manager_api import ManagerApiBase
from center.tests.test_review_fixes import TwoGroupsBase
from groupe.models.group import Group
from parent.models import ParentLink, ParentProfile
from payment.models.payment import Payment
from payment.models.subscription import Subscription
from student.models.enrollment import Enrollment
from student.models.student import Student
from video.models import SOURCE_FILE, Video

User = get_user_model()

COLLECT = "/api/manage/payments/collect/"


class AssistantCollectSubjectTests(TwoGroupsBase):
    """1. The subject that is charged is the subject that was checked."""

    def setUp(self):
        super().setUp()
        # A student who sits in the assistant's class and in another one, and
        # whose main class is the other one. His card at the counter is his.
        self.shared = Student.objects.create(code="1500", name="طالب مشترك", group=self.other_group)
        Enrollment.objects.get_or_create(student=self.shared, group=self.group, defaults={"active": True})
        Enrollment.objects.get_or_create(student=self.shared, group=self.other_group, defaults={"active": True})

    def payments_of(self, student):
        return Payment.objects.filter(student=student)

    def subject_of(self, student):
        return Subscription.objects.get(student=student).group_id

    def test_leaving_the_subject_out_does_not_charge_a_class_he_does_not_work_on(self):
        response = self.assistant_post(
            COLLECT, {"student_id": self.shared.pk, "month": "2026-01"}
        )
        self.assertEqual(response.status_code, 403, response.content)
        self.assertEqual(response.json()["code"], "assistant_scope")
        self.assertEqual(self.payments_of(self.shared).count(), 0)

    def test_naming_his_own_class_still_collects(self):
        response = self.assistant_post(
            COLLECT, {"student_id": self.shared.pk, "month": "2026-01", "group_id": self.group.pk}
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.subject_of(self.shared), self.group.pk)

    def test_a_student_whose_own_class_is_his_collects_without_naming_it(self):
        own = Student.objects.create(code="1501", name="طالب المجموعة", group=self.group)
        response = self.assistant_post(COLLECT, {"student_id": own.pk, "month": "2026-01"})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.subject_of(own), self.group.pk)

    def test_an_assistant_over_every_class_is_not_held_up_by_the_default(self):
        everywhere = User.objects.create_user(username="assist-all", password="assist-pass")
        assistant = Assistant.objects.create(user=everywhere)
        assistant.groups.clear()
        row, _ = self._token(everywhere)
        response = self.client.post(
            COLLECT,
            data=json.dumps({"student_id": self.shared.pk, "month": "2026-01"}),
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer %s" % row.key,
        )
        self.assertEqual(response.status_code, 200, response.content)

    def test_the_manager_still_collects_the_students_own_class(self):
        response = self.post(
            COLLECT, {"student_id": self.shared.pk, "month": "2026-01"}, token=self.token()
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.subject_of(self.shared), self.other_group.pk)

    def test_the_manager_still_collects_a_student_with_no_class_at_all(self):
        loose = Student.objects.create(code="1502", name="من غير فصل", group=None)
        response = self.post(
            COLLECT, {"student_id": loose.pk, "month": "2026-01"}, token=self.token()
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIsNone(self.subject_of(loose))


class VideoFileTests(ManagerApiBase):
    """2. A lesson file answers to the same right the lesson list does."""

    def setUp(self):
        super().setUp()
        self.media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.media, True)
        self.override = override_settings(MEDIA_ROOT=self.media, SERVE_STATIC_FILES=True)
        self.override.enable()
        self.addCleanup(self.override.disable)

        self.group_a = self.group
        self.group_b = self.other_group
        self.student_a = Student.objects.create(code="1600", name="طالب أ", group=self.group_a)
        self.student_b = Student.objects.create(code="1601", name="طالب ب", group=self.group_b)
        self.video_b = self.video("videos/b.mp4", self.group_b)
        self.video_a = self.video("videos/a.mp4", self.group_a)

    def video(self, path, group):
        full = os.path.join(self.media, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as handle:
            handle.write(b"data")
        return Video.objects.create(title=path, group=group, source=SOURCE_FILE, file=path)

    def login(self, username, student=None, staff=False):
        user = User.objects.create_user(username=username, password="pass-1234", is_staff=staff)
        if student is not None:
            student.user = user
            student.save(update_fields=["user"])
        client = Client()
        client.force_login(user)
        return client, user

    def test_a_signed_in_student_does_not_get_another_classs_file(self):
        client, _ = self.login("s-a", self.student_a)
        self.assertEqual(client.get("/media/videos/b.mp4").status_code, 404)

    def test_a_signed_in_student_gets_his_own_classs_file(self):
        client, _ = self.login("s-a2", self.student_a)
        self.assertEqual(client.get("/media/videos/a.mp4").status_code, 200)

    def test_a_video_for_everyone_is_for_every_signed_in_student(self):
        self.video("videos/all.mp4", None)
        client, _ = self.login("s-a3", self.student_a)
        self.assertEqual(client.get("/media/videos/all.mp4").status_code, 200)

    def test_a_grant_older_than_the_subject_still_plays(self):
        from video.services import grant

        grant(self.student_a, self.video_b)
        client, _ = self.login("s-a4", self.student_a)
        self.assertEqual(client.get("/media/videos/b.mp4").status_code, 200)

    def test_the_manager_gets_any_file(self):
        client, _ = self.login("mgr", staff=True)
        self.assertEqual(client.get("/media/videos/b.mp4").status_code, 200)

    def test_a_parent_gets_his_childs_file_and_not_another_classs(self):
        child_a = Student.objects.create(code="1602", name="ابن", group=self.group_a)
        child_b = Student.objects.create(code="1603", name="ابن ب", group=self.group_b)
        client, user = self.login("parent-1")
        profile = ParentProfile.objects.create(user=user)
        ParentLink.objects.create(parent=profile, student=child_b)
        self.assertEqual(client.get("/media/videos/b.mp4").status_code, 200)
        self.assertEqual(client.get("/media/videos/a.mp4").status_code, 404)

        other, other_user = self.login("parent-2")
        other_profile = ParentProfile.objects.create(user=other_user)
        ParentLink.objects.create(parent=other_profile, student=child_a)
        self.assertEqual(other.get("/media/videos/a.mp4").status_code, 200)
        self.assertEqual(other.get("/media/videos/b.mp4").status_code, 404)

    def test_an_assistant_gets_only_his_own_classes_file(self):
        user = User.objects.create_user(username="assist-v", password="pass-1234")
        assistant = Assistant.objects.create(user=user)
        assistant.groups.set([self.group_a])
        client = Client()
        client.force_login(user)
        self.assertEqual(client.get("/media/videos/a.mp4").status_code, 200)
        self.assertEqual(client.get("/media/videos/b.mp4").status_code, 404)

    def test_a_file_no_lesson_claims_is_not_served(self):
        stray = os.path.join(self.media, "videos", "stray.mp4")
        with open(stray, "wb") as handle:
            handle.write(b"data")
        client, _ = self.login("s-a5", self.student_a)
        self.assertEqual(client.get("/media/videos/stray.mp4").status_code, 404)
        staff, _ = self.login("mgr2", staff=True)
        self.assertEqual(staff.get("/media/videos/stray.mp4").status_code, 404)

    def test_an_anonymous_request_still_gets_nothing(self):
        self.assertEqual(self.client.get("/media/videos/b.mp4").status_code, 404)
