"""The online sitting: the server's clock, the autosave, and the hand-in."""
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from exam.models.attempt import GRADED
from exam.models.attempt import SUBMITTED
from exam.models import Answer
from exam.models import Attempt
from exam.models import Exam
from exam.models import PaperQuestion
from exam.models import Question
from exam.services import resume_state
from exam.services import save_answer
from exam.services import start_attempt
from exam.services import submit_attempt
from exam.services.sitting import SittingError
from groupe.models import Group
from student.models import Student
from teacher.models import Teacher


class SittingTests(TestCase):
    def setUp(self):
        self.group = Group.objects.create(name="مجموعة أ", code="G1")
        self.teacher = Teacher.objects.create(name="مدرس")
        self.student = Student.objects.create(name="أحمد", code="1001", group=self.group)
        self.exam = Exam.objects.create(
            group=self.group, title="امتحان الوحدة", date=timezone.localdate(),
            mode="online", duration_minutes=30,
        )
        self.mcq = Question.objects.create(
            group=self.group, teacher=self.teacher, text="2+2؟", kind="mcq",
            choices=["3", "4", "5"], answer="4", points=Decimal("2"),
        )
        self.tf = Question.objects.create(
            group=self.group, teacher=self.teacher, text="القاهرة عاصمة مصر", kind="true_false",
            answer="صح", points=Decimal("1"),
        )
        self.short = Question.objects.create(
            group=self.group, teacher=self.teacher, text="اكتب اسمك", kind="short",
            answer="", points=Decimal("2"),
        )
        for order, question in enumerate([self.mcq, self.tf, self.short], start=1):
            PaperQuestion.objects.create(exam=self.exam, question=question, order=order, points=question.points)

    def test_the_deadline_comes_from_the_exam_not_the_phone(self):
        started = timezone.now()
        attempt = start_attempt(self.exam, self.student, now=started)
        self.assertEqual(attempt.deadline_at, started + timedelta(minutes=30))
        self.assertEqual(attempt.seconds_left(started), 30 * 60)

    def test_a_closed_exam_cannot_be_started(self):
        self.exam.closes_at = timezone.now() - timedelta(minutes=1)
        self.exam.save()
        with self.assertRaises(SittingError) as caught:
            start_attempt(self.exam, self.student)
        self.assertEqual(caught.exception.code, "closed")

    def test_one_sitting_per_student(self):
        first = start_attempt(self.exam, self.student)
        second = start_attempt(self.exam, self.student)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Attempt.objects.count(), 1)

    def test_autosave_overwrites_instead_of_piling_up(self):
        attempt = start_attempt(self.exam, self.student)
        save_answer(attempt, self.mcq, "3")
        save_answer(attempt, self.mcq, "4")
        self.assertEqual(Answer.objects.filter(attempt=attempt, question=self.mcq).count(), 1)
        self.assertEqual(Answer.objects.get(attempt=attempt, question=self.mcq).given, "4")

    def test_the_answer_key_never_reaches_the_phone(self):
        attempt = start_attempt(self.exam, self.student)
        state = resume_state(attempt)
        for row in state["questions"]:
            self.assertNotIn("answer", row)

    def test_the_clock_is_the_servers(self):
        started = timezone.now()
        attempt = start_attempt(self.exam, self.student, now=started)
        state = resume_state(attempt, now=started + timedelta(minutes=10))
        self.assertEqual(state["seconds_left"], 20 * 60)

    def test_an_answer_after_the_deadline_is_refused_and_the_sitting_is_handed_in(self):
        started = timezone.now()
        attempt = start_attempt(self.exam, self.student, now=started)
        save_answer(attempt, self.mcq, "4", now=started)
        with self.assertRaises(SittingError) as caught:
            save_answer(attempt, self.tf, "صح", now=started + timedelta(minutes=31))
        self.assertEqual(caught.exception.code, "time_up")
        attempt.refresh_from_db()
        # Nothing was waiting on a person, so it is marked straight away.
        self.assertEqual(attempt.status, GRADED)
        self.assertTrue(attempt.late)

    def test_machine_graded_questions_are_marked_and_short_answers_wait(self):
        started = timezone.now()
        attempt = start_attempt(self.exam, self.student, now=started)
        save_answer(attempt, self.mcq, "4", now=started)
        save_answer(attempt, self.tf, "غلط", now=started)
        save_answer(attempt, self.short, "أحمد", now=started)
        result = submit_attempt(attempt, now=started + timedelta(minutes=5))
        attempt.refresh_from_db()
        self.assertEqual(result["waiting"], 1)            # the short answer
        self.assertEqual(attempt.score, Decimal("2.00"))  # mcq right, tf wrong
        self.assertEqual(attempt.status, SUBMITTED)
        self.assertEqual(attempt.total, Decimal("5.00"))

    def test_a_question_outside_the_exam_is_refused(self):
        outsider = Question.objects.create(group=self.group, text="مش في الامتحان", kind="mcq",
                                           choices=["أ", "ب"], answer="أ")
        attempt = start_attempt(self.exam, self.student)
        with self.assertRaises(SittingError) as caught:
            save_answer(attempt, outsider, "أ")
        self.assertEqual(caught.exception.code, "not_in_exam")

    def test_handing_in_twice_changes_nothing(self):
        started = timezone.now()
        attempt = start_attempt(self.exam, self.student, now=started)
        save_answer(attempt, self.mcq, "4", now=started)
        submit_attempt(attempt, now=started + timedelta(minutes=1))
        first = Attempt.objects.get(pk=attempt.pk).score
        submit_attempt(attempt, now=started + timedelta(minutes=2))
        self.assertEqual(Attempt.objects.get(pk=attempt.pk).score, first)
        with self.assertRaises(SittingError):
            save_answer(attempt, self.tf, "صح")

    def test_a_sitting_left_open_is_handed_in_by_the_next_look(self):
        started = timezone.now()
        attempt = start_attempt(self.exam, self.student, now=started)
        save_answer(attempt, self.mcq, "4", now=started)
        state = resume_state(attempt, now=started + timedelta(minutes=31))
        attempt.refresh_from_db()
        self.assertEqual(attempt.status, GRADED)
        self.assertEqual(state["status"], "graded")
        self.assertEqual(attempt.score, Decimal("2.00"))
