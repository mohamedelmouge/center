"""The notices feed: numbered, incremental, and read state kept on the server."""
import json

from django.contrib.auth import get_user_model
from django.test import TestCase

from api.models.token import ApiToken
from center.models.notice import Notice
from center.models.notice import NoticeRead

User = get_user_model()


class NoticeTests(TestCase):
    def setUp(self):
        self.manager = User.objects.create_user(username="manager", password="Manager!2026")
        self.manager.is_staff = True
        self.manager.save(update_fields=["is_staff"])
        self.token = ApiToken.objects.create(key="manager-token", user=self.manager).key
        for number in range(1, 4):
            Notice.objects.create(kind="sync", title="رسالة %d" % number)

    def get(self, path, token=None):
        headers = {"HTTP_AUTHORIZATION": "Bearer " + (token or self.token)} if (token or self.token) else {}
        return self.client.get(path, **headers)

    def post(self, path, payload, token=None):
        headers = {"HTTP_AUTHORIZATION": "Bearer " + (token or self.token)} if (token or self.token) else {}
        return self.client.post(path, data=json.dumps(payload), content_type="application/json", **headers)

    def test_the_feed_is_numbered_in_order(self):
        body = self.get("/api/manage/notices/").json()
        self.assertEqual([row["seq"] for row in body["items"]], sorted(row["seq"] for row in body["items"]))
        self.assertEqual(body["last"], body["items"][-1]["seq"])

    def test_only_what_is_after_the_number_asked_for_comes_back(self):
        first = self.get("/api/manage/notices/").json()
        middle = first["items"][1]["seq"]
        second = self.get("/api/manage/notices/?after=%d" % middle).json()
        self.assertTrue(all(row["seq"] > middle for row in second["items"]))
        self.assertEqual(len(second["items"]), len(first["items"]) - 2)

    def test_asking_again_with_the_last_number_brings_nothing(self):
        body = self.get("/api/manage/notices/").json()
        again = self.get("/api/manage/notices/?after=%d" % body["last"]).json()
        self.assertEqual(again["items"], [])
        self.assertEqual(again["last"], body["last"])

    def test_reading_moves_the_marker_and_nothing_is_new_after_it(self):
        body = self.get("/api/manage/notices/").json()
        last = body["last"]
        marked = self.post("/api/manage/notices/read/", {"up_to": last}).json()
        self.assertEqual(marked["read_up_to"], last)
        self.assertEqual(marked["unread"], 0)
        after = self.get("/api/manage/notices/").json()
        self.assertTrue(all(row["new"] is False for row in after["items"]))

    def test_the_marker_never_moves_backwards(self):
        self.post("/api/manage/notices/read/", {"up_to": 3})
        body = self.post("/api/manage/notices/read/", {"up_to": 1}).json()
        self.assertEqual(body["read_up_to"], 3)

    def test_a_reinstalled_phone_sees_no_new_messages_it_already_read(self):
        # A fresh install has no local number at all: it asks from zero, and the
        # server tells it where this manager's reading had got to.
        body = self.get("/api/manage/notices/").json()
        self.post("/api/manage/notices/read/", {"up_to": body["last"]})
        fresh = self.get("/api/manage/notices/?after=0").json()
        self.assertEqual(fresh["unread"], 0)
        self.assertTrue(all(row["new"] is False for row in fresh["items"]))

    def test_a_new_message_after_reading_is_new_again(self):
        body = self.get("/api/manage/notices/").json()
        self.post("/api/manage/notices/read/", {"up_to": body["last"]})
        Notice.objects.create(kind="payment", title="دفعة جديدة")
        after = self.get("/api/manage/notices/?after=%d" % body["last"]).json()
        self.assertEqual(len(after["items"]), 1)
        self.assertTrue(after["items"][0]["new"])
        self.assertEqual(after["unread"], 1)

    def test_a_sync_writes_a_notice(self):
        from center.models.center import Center
        from groupe.models.group import Group
        from center.models.stage import Stage
        from student.models.student import Student
        from teacher.models import Teacher
        from student.models.enrollment import Enrollment
        stage = Stage.objects.create(name="ثالثة")
        teacher = Teacher.objects.create(name="أ. سامي", subject="رياضيات")
        group = Group.objects.create(name="رياضيات أ", stage=stage, teacher=teacher)
        student = Student.objects.create(code="1001", name="علي", group=group)
        Enrollment.objects.get_or_create(student=student, group=group)
        Center.get()
        before = Notice.objects.count()
        self.post(
            "/api/manage/sync/marks/",
            {"marks": [{"client_id": "c-1", "card": "1001#" + group.code, "date": "2026-12-14", "slot": 1}]},
        )
        self.assertEqual(Notice.objects.count(), before + 1)
        self.assertEqual(Notice.objects.order_by("-seq").first().kind, Notice.KIND_SYNC)

    def test_a_student_cannot_read_the_manager_notices(self):
        student_user = User.objects.create_user(username="s1", password="x")
        from student.models.student import Student
        Student.objects.create(code="2001", name="منى", user=student_user)
        token = ApiToken.objects.create(key="student-token", user=student_user).key
        self.assertEqual(self.get("/api/manage/notices/", token).status_code, 403)
