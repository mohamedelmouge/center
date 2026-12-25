"""The manager's exam screens: the bank, the paper builder, results and marking."""
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from center.tests.helpers import MANAGER_PASSWORD
from center.tests.helpers import make_manager
from center.tests.helpers import signed_in
from exam.models import Attempt
from exam.models.attempt import GRADED
from exam.models.attempt import SUBMITTED
from exam.models import Exam
from exam.models import PaperQuestion
from exam.models import Question
from exam.services import save_answer
from exam.services import start_attempt
from exam.services import submit_attempt
from groupe.models import Group
from student.models import Student
from teacher.models import Teacher


class ExamScreenTests(TestCase):
    def setUp(self):
        self.manager = make_manager()
        self.client = signed_in(self.manager)
        self.group = Group.objects.create(name="مجموعة أ", code="G1")
        self.teacher = Teacher.objects.create(name="مدرس")
        self.student = Student.objects.create(name="أحمد", code="1001", group=self.group)
        self.exam = Exam.objects.create(
            group=self.group, title="امتحان الوحدة", date=timezone.localdate(),
            mode="online", duration_minutes=30,
        )

    def test_the_bank_lists_questions(self):
        Question.objects.create(text="2+2؟", kind="mcq", choices=["3", "4"], answer="4")
        response = self.client.get("/manage/questions/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "2+2")

    def test_a_question_is_added_with_its_choices(self):
        response = self.client.post("/manage/questions/new/", {
            "text": "عاصمة مصر؟", "kind": "mcq", "choices_text": "القاهرة\nالجيزة",
            "answer": "القاهرة", "points": "2", "active": "on",
        })
        self.assertEqual(response.status_code, 302)
        question = Question.objects.get(text="عاصمة مصر؟")
        self.assertEqual(question.choices, ["القاهرة", "الجيزة"])
        self.assertEqual(question.answer, "القاهرة")

    def test_an_answer_outside_the_choices_is_refused(self):
        response = self.client.post("/manage/questions/new/", {
            "text": "سؤال", "kind": "mcq", "choices_text": "أ\nب", "answer": "ج", "points": "1",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Question.objects.count(), 0)

    def test_a_true_false_question_needs_the_word(self):
        response = self.client.post("/manage/questions/new/", {
            "text": "القاهرة عاصمة مصر", "kind": "true_false", "answer": "أيوه", "points": "1",
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Question.objects.count(), 0)

    def test_adding_a_question_to_the_paper(self):
        question = Question.objects.create(text="2+2؟", kind="mcq", choices=["3", "4"], answer="4", points=Decimal("2"))
        response = self.client.post(f"/manage/exams/{self.exam.pk}/paper/", {
            "action": "add", "question": question.pk, "points": "3",
        })
        self.assertEqual(response.status_code, 302)
        row = PaperQuestion.objects.get(exam=self.exam, question=question)
        self.assertEqual(row.points, Decimal("3"))

    def test_the_same_question_is_not_added_twice(self):
        question = Question.objects.create(text="2+2؟", kind="mcq", choices=["3", "4"], answer="4")
        for _ in range(2):
            self.client.post(f"/manage/exams/{self.exam.pk}/paper/", {"action": "add", "question": question.pk})
        self.assertEqual(PaperQuestion.objects.filter(exam=self.exam).count(), 1)

    def test_removing_a_question_from_the_paper(self):
        question = Question.objects.create(text="2+2؟", kind="mcq", choices=["3", "4"], answer="4")
        PaperQuestion.objects.create(exam=self.exam, question=question, order=1, points=Decimal("1"))
        self.client.post(f"/manage/exams/{self.exam.pk}/paper/{question.pk}/remove/")
        self.assertEqual(PaperQuestion.objects.filter(exam=self.exam).count(), 0)

    def test_the_paper_keeps_its_order_and_marks(self):
        one = Question.objects.create(text="أول", kind="mcq", choices=["أ", "ب"], answer="أ")
        two = Question.objects.create(text="تاني", kind="mcq", choices=["أ", "ب"], answer="ب")
        first = PaperQuestion.objects.create(exam=self.exam, question=one, order=1, points=Decimal("1"))
        second = PaperQuestion.objects.create(exam=self.exam, question=two, order=2, points=Decimal("1"))
        self.client.post(f"/manage/exams/{self.exam.pk}/paper/", {
            "action": "save",
            f"order_{first.pk}": "2", f"points_{first.pk}": "5",
            f"order_{second.pk}": "1", f"points_{second.pk}": "0.5",
        })
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual((first.order, first.points), (2, Decimal("5")))
        self.assertEqual((second.order, second.points), (1, Decimal("0.5")))

    def _sitting(self):
        mcq = Question.objects.create(text="2+2؟", kind="mcq", choices=["3", "4"], answer="4", points=Decimal("2"))
        short = Question.objects.create(text="اكتب اسمك", kind="short", points=Decimal("2"))
        PaperQuestion.objects.create(exam=self.exam, question=mcq, order=1, points=Decimal("2"))
        PaperQuestion.objects.create(exam=self.exam, question=short, order=2, points=Decimal("2"))
        started = timezone.now()
        attempt = start_attempt(self.exam, self.student, now=started)
        save_answer(attempt, mcq, "4", now=started)
        save_answer(attempt, short, "أحمد", now=started)
        submit_attempt(attempt, now=started)
        return attempt, short

    def test_results_lists_the_sitting_and_what_is_waiting(self):
        self._sitting()
        response = self.client.get(f"/manage/exams/{self.exam.pk}/results/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "أحمد")
        self.assertContains(response, "مستنية تصحيح")

    def test_marking_a_short_answer_closes_the_sitting(self):
        attempt, short = self._sitting()
        answer = attempt.answers.get(question=short)
        response = self.client.post(f"/manage/exams/attempt/{attempt.pk}/", {
            f"mark_{answer.pk}": "1.5",
        })
        self.assertEqual(response.status_code, 302)
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, GRADED)
        self.assertEqual(attempt.score, Decimal("3.50"))

    def test_a_mark_above_the_question_total_is_refused(self):
        attempt, short = self._sitting()
        answer = attempt.answers.get(question=short)
        self.client.post(f"/manage/exams/attempt/{attempt.pk}/", {f"mark_{answer.pk}": "99"})
        answer.refresh_from_db()
        self.assertIsNone(answer.awarded)
        self.assertEqual(Attempt.objects.get(pk=attempt.pk).status, SUBMITTED)

    def test_a_question_on_a_paper_cannot_be_deleted(self):
        question = Question.objects.create(text="2+2؟", kind="mcq", choices=["3", "4"], answer="4")
        PaperQuestion.objects.create(exam=self.exam, question=question, order=1, points=Decimal("1"))
        self.client.post(f"/manage/questions/{question.pk}/delete/")
        self.assertTrue(Question.objects.filter(pk=question.pk).exists())

    def test_an_assistant_cannot_open_the_bank(self):
        from django.contrib.auth import get_user_model

        from assistant.models import Assistant

        # An assistant is not staff: the counter account is deliberately not a
        # manager account (is_staff would win over the assistant row).
        assistant = get_user_model().objects.create_user(
            username="helper", password=MANAGER_PASSWORD, first_name="مساعد")
        Assistant.objects.create(user=assistant)
        client = signed_in(assistant, MANAGER_PASSWORD)
        response = client.get("/manage/questions/")
        self.assertIn(response.status_code, (302, 403))
