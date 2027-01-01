"""The audit round: attendance, exams, isolation, uploads.

Each test names the defect it locks: a race answered as an error, an answer key
that could never match, a mark outside the question, a sitting that ran on after
the manager closed the exam, a control file that could be committed, a print
file named by a student, and an upload that was not a video at all.
"""
import json
from decimal import Decimal
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import Client, TestCase
from django.utils import timezone

from attendance.models.attendance import Attendance
from attendance import services as attendance_services
from center import services
from center.models.center import Center
from center.models.stage import Stage
from center.tests.test_manager_api import ManagerApiBase
from exam.models.attempt import Attempt, OPEN, SUBMITTED
from exam.models.exam import Exam, ONLINE
from exam.models.question import MCQ, SHORT, TRUE_FALSE, Question
from exam.services.grading import mark_question
from exam.services.sitting import SittingError, save_answer, start_attempt
from groupe.models.group import Group
from groupe.models.subject import Subject
from printing import services as printing_services
from student.models.student import Student
from teacher.models import Teacher

User = get_user_model()
BASE_DIR = Path(__file__).resolve().parent.parent.parent


class AttendanceRaceTests(ManagerApiBase):
    """Attendance: the loser of a race is told "already", not "an error"."""

    def test_a_row_written_by_the_other_phone_is_handed_back(self):
        # a student with no attendance of his own, so the count is this test's
        student = self.student_session
        day = services.today()
        first, created = attendance_services.record_attendance(student, self.group, day=day)
        self.assertTrue(created)
        real = Attendance.objects.get_or_create
        calls = {"n": 0}

        def get_or_create_losing_the_race(*args, **kwargs):
            calls["n"] += 1
            if calls["n"] == 1:
                raise IntegrityError("the other phone wrote it")
            return real(*args, **kwargs)

        with mock.patch.object(Attendance.objects, "get_or_create", side_effect=get_or_create_losing_the_race):
            record, created = attendance_services.record_attendance(student, self.group, day=day)
        self.assertFalse(created)
        self.assertEqual(record.pk, first.pk)
        self.assertEqual(Attendance.objects.filter(student=student, date=day).count(), 1)

    def test_a_second_scan_of_the_same_card_says_already(self):
        code = self.student_month.code
        first = attendance_services.scan_student(code)
        second = attendance_services.scan_student(code)
        self.assertEqual(first["status"], "ok")
        self.assertEqual(second["status"], "already")

    def test_a_makeup_is_marked_as_one(self):
        stranger = Student.objects.create(code="1700", name="طالب من فصل تاني", group=self.other_group)
        result = attendance_services.record_makeup(f"{stranger.code}#{self.group.code}")
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["record"].status, Attendance.STATUS_MAKEUP)
        self.assertEqual(result["record"].group_id, self.group.pk)

    def test_an_assistant_cannot_mark_a_class_he_does_not_have(self):
        user = User.objects.create_user(username="assist-a", password="pass-1234")
        from assistant.models.assistant import Assistant
        from api.models import ApiToken

        assistant = Assistant.objects.create(user=user)
        assistant.groups.set([self.group])
        token = ApiToken.objects.get_or_create(key="assist-a-token", defaults={"user": user})[0].key
        code = f"{self.student_other.code}#{self.other_group.code}"
        response = self.client.post(
            "/api/manage/attendance/scan/",
            data=json.dumps({"code": code}),
            content_type="application/json",
            HTTP_AUTHORIZATION="Bearer %s" % token,
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Attendance.objects.filter(student=self.student_other).exists())


class ExamGradingTests(TestCase):
    """Exams: the key that can never match, the mark outside the question."""

    def setUp(self):
        Center.objects.update_or_create(pk=1, defaults={"name": "سنتر", "currency": "ج.م"})
        self.teacher = Teacher.objects.create(name="أ. سامي", subject="رياضة")
        subject = Subject.objects.create(name="رياضيات")
        self.group = Group.objects.create(name="أ", subject=subject)
        self.student = Student.objects.create(code="3001", name="طالب", group=self.group)
        self.exam = Exam.objects.create(
            title="امتحان", group=self.group, max_score=10, mode=ONLINE, date=services.today(),
            duration_minutes=30, opens_at=timezone.now() - timezone.timedelta(hours=1),
            closes_at=timezone.now() + timezone.timedelta(hours=1),
        )

    def paper(self, question, points=Decimal("5")):
        from exam.models.paper import PaperQuestion

        PaperQuestion.objects.create(exam=self.exam, question=question, points=points, order=1)

    def test_a_choice_matches_after_tidying_the_typed_text(self):
        question = Question.objects.create(
            text="٢+٢", kind=MCQ, choices=["3", "4", "5"], answer="4", points=Decimal("5")
        )
        self.assertTrue(question.correct("4"))
        self.assertTrue(question.correct(" 4 "))
        self.assertFalse(question.correct("5"))
        self.assertFalse(question.correct(""))

    def test_a_key_that_is_not_one_of_the_choices_is_refused(self):
        question = Question(
            text="٢+٢", kind=MCQ, choices=["3", "4", "5"], answer="٤", points=Decimal("5")
        )
        with self.assertRaises(ValidationError) as caught:
            question.clean()
        self.assertIn("answer", caught.exception.message_dict)

    def test_a_mark_above_the_question_is_refused(self):
        question = Question.objects.create(
            text="اشرح", kind=SHORT, answer="", points=Decimal("5")
        )
        self.paper(question, points=Decimal("5"))
        attempt = start_attempt(self.exam, self.student)
        with self.assertRaises(ValueError):
            mark_question(attempt, question, Decimal("9"))
        with self.assertRaises(ValueError):
            mark_question(attempt, question, Decimal("-1"))
        mark_question(attempt, question, Decimal("4"))
        attempt.refresh_from_db()
        self.assertEqual(attempt.score, Decimal("4.00"))

    def test_a_sitting_stops_when_the_manager_closes_the_exam(self):
        question = Question.objects.create(text="سؤال", kind=MCQ, choices=["أ", "ب"], answer="أ")
        self.paper(question)
        earlier = timezone.now() - timezone.timedelta(minutes=5)
        attempt = start_attempt(self.exam, self.student, now=earlier)
        # the manager closes the exam while the phone is still sitting
        self.exam.closes_at = timezone.now() - timezone.timedelta(minutes=1)
        self.exam.save(update_fields=["closes_at"])
        with self.assertRaises(SittingError) as caught:
            save_answer(attempt, question, "أ")
        self.assertEqual(caught.exception.code, "closed")
        attempt.refresh_from_db()
        self.assertNotEqual(attempt.status, OPEN)
        self.assertIsNotNone(attempt.submitted_at)

    def test_a_second_phone_opening_the_same_sitting_gets_the_row_that_exists(self):
        question = Question.objects.create(text="سؤال", kind=MCQ, choices=["أ", "ب"], answer="أ")
        self.paper(question)
        first = start_attempt(self.exam, self.student)
        real = Attempt.objects.create

        def create_losing_the_race(*args, **kwargs):
            raise IntegrityError("the other phone wrote it")

        with mock.patch.object(Attempt.objects, "create", side_effect=create_losing_the_race):
            again = start_attempt(self.exam, self.student)
        self.assertEqual(again.pk, first.pk)
        self.assertEqual(Attempt.objects.filter(exam=self.exam, student=self.student).count(), 1)

    def test_the_hand_in_answer_carries_the_word_for_the_state(self):
        question = Question.objects.create(
            text="سؤال", kind=TRUE_FALSE, choices=["صح", "غلط"], answer="صح"
        )
        self.paper(question)
        start_attempt(self.exam, self.student)
        user = User.objects.create_user(username="s3001", password="pass-1234")
        self.student.user = user
        self.student.save(update_fields=["user"])
        from api.models import ApiToken

        token = ApiToken.objects.create(key="exam-token", user=user)
        response = self.client.post(
            f"/api/exams/{self.exam.pk}/submit/", HTTP_AUTHORIZATION="Bearer %s" % token.key
        )
        self.assertEqual(response.status_code, 200, response.content)
        # the word for the state, not the stored number
        self.assertIn(response.json()["status"], ("submitted", "graded"))


class IsolationTests(TestCase):
    """Per-center isolation: what must never leave one center's own file."""

    def test_the_control_file_is_never_committed(self):
        ignored = (BASE_DIR / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("control.sqlite3", ignored)

    def test_every_launcher_migrates_the_control_file(self):
        for name in (
            "update_windows.bat",
            "run_windows.bat",
            "run_lan_windows.bat",
            "run.sh",
            "run_lan.sh",
        ):
            text = (BASE_DIR / name).read_text(encoding="utf-8", errors="replace")
            self.assertIn(
                "migrate --database=control", text,
                f"{name} does not create the control tables, so the hub pages have none",
            )

    def test_a_print_file_name_cannot_leave_its_center_folder(self):
        # a student's name is typed by the manager and can hold a slash or dots
        name = printing_services._safe_name("كارت ../../etc/passwd")
        self.assertNotIn("/", name)
        self.assertNotIn("..", name)

    def test_a_print_file_name_survives_a_name_of_only_punctuation(self):
        self.assertEqual(printing_services._safe_name("///"), "print")
        self.assertEqual(printing_services._safe_name(""), "print")


class UploadTests(ManagerApiBase):
    """Uploads: a video is a video, and not the whole disk."""

    def setUp(self):
        super().setUp()
        self.client.force_login(self.manager)

    def upload(self, name, size=1024, body=None):
        from django.core.files.uploadedfile import SimpleUploadedFile

        content = body if body is not None else b"x" * size
        return self.client.post(
            "/manage/videos/upload/",
            {"title": "درس", "file": SimpleUploadedFile(name, content)},
        )

    def test_a_file_that_is_not_a_video_is_refused(self):
        from video.models import Video

        response = self.upload("page.html", body=b"<script>alert(1)</script>")
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Video.objects.exists())

    def test_a_video_larger_than_the_cap_is_refused(self):
        from video.models import Video

        # the cap is lowered instead of sending half a gigabyte through the test
        with mock.patch("manager.videos.views.VIDEO_MAX_BYTES", 4):
            self.upload("big.mp4", body=b"x" * 16)
        self.assertFalse(Video.objects.exists())

    def test_a_video_is_accepted(self):
        from video.models import Video

        self.upload("lesson.mp4")
        self.assertEqual(Video.objects.count(), 1)
        self.assertTrue(Video.objects.first().file.name.endswith(".mp4"))
