"""An answer the server did not understand is refused, not reported as saved.

A phone that sends the wrong key used to get `saved: true` with an empty answer
stored, and the student lost the marks without anyone noticing.
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from api.tokens import issue_token
from center.models.center import Center
from exam.models.answer import Answer
from exam.models.exam import Exam
from exam.models.paper import PaperQuestion
from exam.models.question import Question
from groupe.models.group import Group
from student.models.student import Student

User = get_user_model()


class ExamAnswerBodyTests(TestCase):
    def setUp(self):
        Center.get()
        self.group = Group.objects.create(name="فيزياء", code="B1", monthly_fee=Decimal("500"))
        user = User.objects.create_user(username="mona", password="student-pass-123")
        self.student = Student.objects.create(name="منى", code="1002", group=self.group, user=user)
        self.exam = Exam.objects.create(
            group=self.group, title="امتحان", date=timezone.localdate(), max_score=Decimal("10"),
            duration_minutes=30, mode="online", opens_at=timezone.now() - timedelta(hours=1),
            closes_at=timezone.now() + timedelta(hours=1),
        )
        self.question = Question.objects.create(
            group=self.group, text="عاصمة مصر؟", kind="mcq",
            choices=["القاهرة", "الجيزة"], answer="القاهرة", points=Decimal("10"),
        )
        PaperQuestion.objects.create(exam=self.exam, question=self.question, points=Decimal("10"))
        self.token = issue_token(user)
        self.client.post(f"/api/exams/{self.exam.pk}/start/", {}, content_type="application/json",
                         HTTP_AUTHORIZATION=f"Bearer {self.token}")

    def answer(self, body):
        return self.client.post(
            f"/api/exams/{self.exam.pk}/answer/", body, content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )

    def test_a_body_without_an_answer_is_refused(self):
        response = self.answer({"question": self.question.pk, "answer": "القاهرة"})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "missing_answer")
        self.assertEqual(Answer.objects.count(), 0)

    def test_an_empty_answer_is_a_real_answer(self):
        response = self.answer({"question": self.question.pk, "given": ""})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Answer.objects.get().given, "")

    def test_the_right_answer_is_saved_and_scored(self):
        self.answer({"question": self.question.pk, "given": "القاهرة"})
        self.assertEqual(Answer.objects.get().given, "القاهرة")
        result = self.client.post(
            f"/api/exams/{self.exam.pk}/submit/", {}, content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        self.assertEqual(result.json()["score"], "10.00")
