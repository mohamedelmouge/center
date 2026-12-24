"""The student app's exam API: the list, the sitting, the autosave, the hand-in."""
import json
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from api.models.device import Device
from center.tests.helpers import STUDENT_PASSWORD
from center.tests.helpers import make_student_account
from exam.models import Attempt
from exam.models import Exam
from exam.models import PaperQuestion
from exam.models import Question
from groupe.models import Group
from student.models import Student


class ExamApiTests(TestCase):
    def setUp(self):
        self.group = Group.objects.create(name="مجموعة أ", code="G1")
        self.other_group = Group.objects.create(name="مجموعة ب", code="G2")
        self.student = Student.objects.create(name="أحمد", code="1001", group=self.group, pay_type="monthly")
        make_student_account(self.student)
        self.exam = Exam.objects.create(
            group=self.group, title="امتحان الوحدة", date=timezone.localdate(),
            mode="online", duration_minutes=20,
        )
        self.mcq = Question.objects.create(text="2+2؟", kind="mcq", choices=["3", "4"], answer="4", points=Decimal("2"))
        self.short = Question.objects.create(text="اكتب اسمك", kind="short", points=Decimal("1"))
        PaperQuestion.objects.create(exam=self.exam, question=self.mcq, order=1, points=Decimal("2"))
        PaperQuestion.objects.create(exam=self.exam, question=self.short, order=2, points=Decimal("1"))
        self.device = Device.objects.create(key="phone-1", name="موبايل", app="student")
        self.device.approve()
        self.token = self._login()

    def _login(self):
        response = self.client.post(
            "/api/login/", data=json.dumps({"code": "1001", "password": STUDENT_PASSWORD}),
            content_type="application/json", HTTP_X_DEVICE_ID="phone-1",
        )
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()["token"]

    def _get(self, path):
        return self.client.get(path, HTTP_AUTHORIZATION="Bearer " + self.token, HTTP_X_DEVICE_ID="phone-1")

    def _post(self, path, body=None):
        return self.client.post(
            path, data=json.dumps(body or {}), content_type="application/json",
            HTTP_AUTHORIZATION="Bearer " + self.token, HTTP_X_DEVICE_ID="phone-1",
        )

    def test_the_list_shows_the_exam_and_its_state(self):
        data = self._get("/api/exams/").json()
        self.assertEqual(len(data["rows"]), 1)
        self.assertEqual(data["rows"][0]["state"], "new")
        self.assertTrue(data["rows"][0]["open"])

    def test_starting_sends_the_questions_without_the_answers(self):
        data = self._post(f"/api/exams/{self.exam.pk}/start/").json()
        self.assertEqual(len(data["questions"]), 2)
        self.assertTrue(data["seconds_left"] > 0)
        for row in data["questions"]:
            self.assertNotIn("answer", row)

    def test_an_answer_is_saved_and_the_clock_comes_back(self):
        self._post(f"/api/exams/{self.exam.pk}/start/")
        data = self._post(f"/api/exams/{self.exam.pk}/answer/", {"question": self.mcq.pk, "given": "4"}).json()
        self.assertTrue(data["saved"])
        self.assertIn("seconds_left", data)
        attempt = Attempt.objects.get(exam=self.exam, student=self.student)
        self.assertEqual(attempt.answers.get(question=self.mcq).given, "4")

    def test_the_state_brings_back_what_was_saved(self):
        self._post(f"/api/exams/{self.exam.pk}/start/")
        self._post(f"/api/exams/{self.exam.pk}/answer/", {"question": self.mcq.pk, "given": "3"})
        data = self._get(f"/api/exams/{self.exam.pk}/state/").json()
        saved = {row["id"]: row["given"] for row in data["questions"]}
        self.assertEqual(saved[self.mcq.pk], "3")

    def test_handing_in_returns_the_mark_and_the_short_answer_waits(self):
        self._post(f"/api/exams/{self.exam.pk}/start/")
        self._post(f"/api/exams/{self.exam.pk}/answer/", {"question": self.mcq.pk, "given": "4"})
        self._post(f"/api/exams/{self.exam.pk}/answer/", {"question": self.short.pk, "given": "أحمد"})
        data = self._post(f"/api/exams/{self.exam.pk}/submit/").json()
        self.assertEqual(data["score"], "2.00")
        self.assertEqual(data["total"], "3.00")
        self.assertEqual(data["waiting"], 1)

    def test_an_answer_after_the_deadline_is_refused(self):
        self._post(f"/api/exams/{self.exam.pk}/start/")
        attempt = Attempt.objects.get(exam=self.exam, student=self.student)
        attempt.deadline_at = timezone.now() - timedelta(minutes=1)
        attempt.save(update_fields=["deadline_at"])
        response = self._post(f"/api/exams/{self.exam.pk}/answer/", {"question": self.mcq.pk, "given": "4"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "time_up")

    def test_another_class_exam_is_refused(self):
        stranger = Exam.objects.create(group=self.other_group, title="امتحان تاني", date=timezone.localdate(),
                                       mode="online", duration_minutes=10)
        response = self._post(f"/api/exams/{stranger.pk}/start/")
        self.assertEqual(response.status_code, 403)

    def test_a_second_start_after_handing_in_is_refused(self):
        self._post(f"/api/exams/{self.exam.pk}/start/")
        self._post(f"/api/exams/{self.exam.pk}/submit/")
        response = self._post(f"/api/exams/{self.exam.pk}/start/")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "already_done")

    def test_the_list_marks_a_finished_exam(self):
        self._post(f"/api/exams/{self.exam.pk}/start/")
        self._post(f"/api/exams/{self.exam.pk}/submit/")
        rows = self._get("/api/exams/").json()["rows"]
        self.assertEqual(rows[0]["state"], "graded")
