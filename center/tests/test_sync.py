"""Acceptance tests for per-subject attendance and the offline sync.

The rules this file protects:

* a card says which subject it belongs to - ``<student code>#<group code>`` - and
  marks that subject only; an old card with just the number still marks his main
  group;
* a lesson is (group, day, slot), so a group that meets twice in a day has two
  lessons and not one;
* the database, not the phone, decides whether an attendance row already exists,
  so a retried request and two phones scanning the same lesson both end with a
  single row;
* every sync item is answered synced, duplicate or rejected, with a reason;
* the student app's snapshot holds that one student's record and never the roster.
"""
import json

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

from center import services
from api.models.token import ApiToken
from attendance.models.attendance import Attendance
from center.models.center import Center
from student.models.enrollment import Enrollment
from groupe.models.group import Group
from api.models.session import Session
from center.models.stage import Stage
from student.models.student import Student
from attendance.models.syncmark import SyncMark
from teacher.models import Teacher

User = get_user_model()


class SyncBase(TestCase):
    def setUp(self):
        self.today = services.today()
        center = Center.get()
        center.name = "سنتر النور"
        center.currency = "ج.م"
        center.save()

        self.stage = Stage.objects.create(name="الثالث الثانوي", sort=1)
        self.teacher = Teacher.objects.create(name="أ. سامي", subject="رياضيات")
        self.math = Group.objects.create(
            name="رياضيات أ", stage=self.stage, teacher=self.teacher)
        self.physics = Group.objects.create(
            name="فيزياء أ", stage=self.stage, teacher=self.teacher)
        self.chemistry = Group.objects.create(
            name="كيمياء أ", stage=self.stage, teacher=self.teacher)

        self.ali = Student.objects.create(code="1001", name="علي", group=self.math)
        Enrollment.objects.get_or_create(student=self.ali, group=self.math)
        Enrollment.objects.get_or_create(student=self.ali, group=self.physics)

        self.mona = Student.objects.create(code="1002", name="منى", group=self.physics)
        Enrollment.objects.get_or_create(student=self.mona, group=self.physics)

        self.manager = User.objects.create_user(username="manager", password="Manager!2026")
        self.manager.is_staff = True
        self.manager.save(update_fields=["is_staff"])
        self.manager_token = ApiToken.objects.create(key="manager-token", user=self.manager).key

    # -- helpers ---------------------------------------------------------
    def get(self, path, token=None):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
        return self.client.get(path, **headers)

    def post(self, path, payload=None, token=None):
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"} if token else {}
        return self.client.post(
            path,
            data=json.dumps(payload or {}),
            content_type="application/json",
            **headers,
        )

    def card(self, student, group):
        return f"{student.code}#{group.code}"

    def scan(self, card, token=None):
        return self.post("/api/manage/attendance/scan/", {"code": card}, token or self.manager_token)

    def mark(self, client_id, card, date=None, slot=1, device="phone-1"):
        return {
            "client_id": client_id,
            "card": card,
            "date": (date or self.today).isoformat(),
            "slot": slot,
            "device": device,
        }

    def sync(self, items, token=None):
        return self.post(
            "/api/manage/sync/marks/",
            {"marks": items},
            self.manager_token if token is None else token,
        )


class CardTests(SyncBase):
    def test_a_card_marks_only_the_subject_it_names(self):
        response = self.scan(self.card(self.ali, self.physics))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(Attendance.objects.count(), 1)
        self.assertEqual(Attendance.objects.get().group, self.physics)

    def test_his_two_subjects_are_two_separate_lessons(self):
        self.scan(self.card(self.ali, self.math))
        self.scan(self.card(self.ali, self.physics))
        rows = Attendance.objects.filter(student=self.ali)
        self.assertEqual(rows.count(), 2)
        self.assertEqual({row.group_id for row in rows}, {self.math.id, self.physics.id})

    def test_an_old_card_still_marks_his_main_group(self):
        response = self.scan("1001")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(Attendance.objects.get().group, self.math)

    def test_a_second_scan_of_the_same_subject_is_told_not_written_again(self):
        self.scan(self.card(self.ali, self.math))
        response = self.scan(self.card(self.ali, self.math))
        self.assertEqual(response.json()["status"], "already")
        self.assertEqual(Attendance.objects.count(), 1)

    def test_a_student_not_enrolled_is_refused_and_written_nowhere(self):
        response = self.scan(self.card(self.ali, self.chemistry))
        self.assertEqual(response.status_code, 409, response.content)
        body = response.json()
        self.assertEqual(body["status"], "not_enrolled")
        self.assertEqual(Attendance.objects.count(), 0)
        self.assertIn("فيزياء أ", body["enrolled"])
        self.assertIn("رياضيات أ", body["enrolled"])

    def test_the_makeup_button_records_it_as_a_makeup(self):
        response = self.post(
            "/api/manage/attendance/makeup/",
            {"code": self.card(self.ali, self.chemistry)},
            self.manager_token,
        )
        self.assertEqual(response.status_code, 200, response.content)
        row = Attendance.objects.get()
        self.assertEqual(row.group, self.chemistry)
        self.assertEqual(row.status, Attendance.STATUS_MAKEUP)

    def test_a_group_that_meets_twice_has_two_lessons(self):
        services.record_attendance(self.ali, self.math, day=self.today, slot=1)
        services.record_attendance(self.ali, self.math, day=self.today, slot=2)
        self.assertEqual(Attendance.objects.filter(student=self.ali, group=self.math).count(), 2)
        self.assertEqual(Session.objects.filter(group=self.math, date=self.today).count(), 2)

    def test_a_group_code_is_given_to_every_group(self):
        for group in (self.math, self.physics, self.chemistry):
            self.assertTrue(group.code, "every group needs a code for its cards")
        self.assertEqual(Group.objects.values_list("code", flat=True).distinct().count(), 3)


class SyncTests(SyncBase):
    def test_a_lost_answer_does_not_record_twice(self):
        item = self.mark("phone-1-scan-1", self.card(self.ali, self.math))
        first = self.sync([item])
        self.assertEqual(first.json()["results"][0]["outcome"], "synced")

        again = self.sync([item])          # the phone never saw the first answer
        body = again.json()["results"][0]
        self.assertEqual(body["outcome"], "duplicate")
        self.assertTrue(body["replayed"])
        self.assertEqual(Attendance.objects.count(), 1)
        self.assertEqual(SyncMark.objects.count(), 1)

    def test_two_phones_scanning_the_same_lesson_make_one_row(self):
        from_phone_a = self.mark("phone-a-scan-1", self.card(self.ali, self.math), device="phone-a")
        from_phone_b = self.mark("phone-b-scan-1", self.card(self.ali, self.math), device="phone-b")
        response = self.sync([from_phone_a, from_phone_b])
        outcomes = [row["outcome"] for row in response.json()["results"]]
        self.assertEqual(outcomes, ["synced", "duplicate"])
        self.assertEqual(Attendance.objects.count(), 1)

    def test_the_two_phones_can_be_in_either_order(self):
        first = self.mark("phone-b-scan-1", self.card(self.ali, self.math), device="phone-b")
        second = self.mark("phone-a-scan-1", self.card(self.ali, self.math), device="phone-a")
        response = self.sync([first, second])
        self.assertEqual(
            [row["outcome"] for row in response.json()["results"]], ["synced", "duplicate"]
        )
        self.assertEqual(Attendance.objects.count(), 1)

    def test_the_database_itself_refuses_a_second_row(self):
        services.record_attendance(self.ali, self.math, day=self.today)
        session = Session.objects.get(group=self.math, date=self.today, slot=1)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Attendance.objects.create(
                    student=self.ali, session=session, group=self.math, date=self.today
                )

    def test_a_second_lesson_the_same_day_is_a_different_lesson(self):
        first = self.mark("scan-slot-1", self.card(self.ali, self.math), slot=1)
        second = self.mark("scan-slot-2", self.card(self.ali, self.math), slot=2)
        response = self.sync([first, second])
        self.assertEqual(
            [row["outcome"] for row in response.json()["results"]], ["synced", "synced"]
        )
        self.assertEqual(Attendance.objects.filter(student=self.ali).count(), 2)

    def test_rejected_items_say_why_and_write_nothing(self):
        items = [
            self.mark("c-unknown", "9999#" + self.math.code),
            self.mark("c-not-enrolled", self.card(self.ali, self.chemistry)),
            dict(self.mark("c-bad-date", self.card(self.ali, self.math)), date="not-a-date"),
        ]
        response = self.sync(items)
        results = response.json()["results"]
        self.assertEqual([row["outcome"] for row in results], ["rejected"] * 3)
        self.assertEqual(
            [row["reason"] for row in results], ["unknown_student", "not_enrolled", "bad_date"]
        )
        self.assertEqual(Attendance.objects.count(), 0)
        self.assertEqual(SyncMark.objects.count(), 0)

    def test_an_old_card_syncs_to_his_main_group(self):
        response = self.sync([self.mark("c-old-card", "1001")])
        self.assertEqual(response.json()["results"][0]["outcome"], "synced")
        self.assertEqual(Attendance.objects.get().group, self.math)

    def test_an_item_without_a_client_id_is_refused(self):
        item = self.mark("", self.card(self.ali, self.math))
        response = self.sync([item])
        self.assertEqual(response.json()["results"][0]["reason"], "missing_client_id")
        self.assertEqual(Attendance.objects.count(), 0)

    def test_the_answer_counts_the_outcomes(self):
        items = [
            self.mark("c-1", self.card(self.ali, self.math)),
            self.mark("c-2", self.card(self.mona, self.physics)),
            self.mark("c-3", "9999#X"),
        ]
        counts = self.sync(items).json()["counts"]
        self.assertEqual(counts, {"synced": 2, "duplicate": 0, "rejected": 1})

    def test_a_bad_body_is_refused(self):
        response = self.post("/api/manage/sync/marks/", {"marks": "nope"}, self.manager_token)
        self.assertEqual(response.status_code, 400, response.content)


class SnapshotTests(SyncBase):
    def test_the_manager_snapshot_carries_the_codes_the_phone_needs(self):
        self.scan(self.card(self.ali, self.math))
        body = self.get("/api/manage/sync/", self.manager_token).json()

        self.assertEqual(body["month"], services.month_key(self.today))
        codes = {row["code"] for row in body["students"]}
        self.assertEqual(codes, {"1001", "1002"})
        ali = next(row for row in body["students"] if row["code"] == "1001")
        self.assertEqual(set(ali["groups"]), {self.math.code, self.physics.code})
        self.assertTrue(all(group["code"] for group in body["groups"]))
        self.assertEqual(body["attendance"][0]["student"], "1001")
        self.assertEqual(body["attendance"][0]["group"], self.math.code)

    def test_the_student_snapshot_holds_only_his_own_record(self):
        user = User.objects.create_user(username="ali", password="pass-ali")
        self.ali.user = user
        self.ali.save(update_fields=["user"])
        token = ApiToken.objects.create(key="ali-token", user=user).key

        response = self.get("/api/sync/", token)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.text
        self.assertIn("1001", body)
        self.assertNotIn("1002", body)
        self.assertNotIn("منى", body)
        self.assertNotIn('"students"', body)      # no roster at all

    def test_a_student_token_cannot_read_the_center_roster(self):
        user = User.objects.create_user(username="ali2", password="pass-ali")
        self.ali.user = user
        self.ali.save(update_fields=["user"])
        token = ApiToken.objects.create(key="ali-token-2", user=user).key

        response = self.get("/api/manage/sync/", token)
        self.assertEqual(response.status_code, 403, response.content)
        self.assertEqual(response.json()["code"], "not_manager")

    def test_the_snapshots_need_a_token(self):
        self.assertEqual(self.get("/api/manage/sync/").status_code, 401)
        self.assertEqual(self.get("/api/sync/").status_code, 401)
        self.assertEqual(self.sync([], token="").status_code, 401)
