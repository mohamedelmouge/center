"""Sitting an online exam: the server's clock, the autosave, and the hand-in.

The phone is never trusted with time. Every call is checked against the
attempt's own deadline, which the server wrote when the sitting started, and
answers stop being accepted the moment that deadline passes. A sitting that is
left open is handed in by the next call that touches it, so a phone that died
still gets its saved answers counted.
"""
from django.db import IntegrityError
from django.db import transaction
from django.utils import timezone

from exam.models.answer import Answer
from exam.models.attempt import OPEN
from exam.models.attempt import SUBMITTED
from exam.models.attempt import Attempt
from exam.services.grading import grade_attempt


class SittingError(Exception):
    """A refusal with a code the app can translate."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def start_attempt(exam, student, now=None):
    """Open the sitting, or hand back the one already open."""
    now = now or timezone.now()
    if not exam.is_online:
        raise SittingError("not_online", "الامتحان ده مش أونلاين.")
    if not exam.open_now(now):
        raise SittingError("closed", "الامتحان مش مفتوح دلوقتي.")
    if not exam.paper.exists():
        raise SittingError("empty", "الامتحان لسه من غير أسئلة.")
    with transaction.atomic():
        attempt = Attempt.objects.select_for_update().filter(exam=exam, student=student).first()
        if attempt is not None:
            if attempt.status != OPEN:
                raise SittingError("already_done", "الطالب سلّم الامتحان ده قبل كده.")
            return attempt
        questions = list(exam.paper.order_by("order", "id").values_list("question_id", flat=True))
        if exam.shuffle:
            import random

            random.shuffle(questions)
        try:
            with transaction.atomic():
                return Attempt.objects.create(
                    exam=exam,
                    student=student,
                    started_at=now,
                    deadline_at=exam.deadline_from(now),
                    order=questions,
                )
        except IntegrityError:
            # the same student's phone asked twice at once: the row that exists
            # is his sitting, and it is handed back instead of an error page
            attempt = Attempt.objects.filter(exam=exam, student=student).first()
            if attempt is None:
                raise
            if attempt.status != OPEN:
                raise SittingError("already_done", "الطالب سلّم الامتحان ده قبل كده.")
            return attempt


def save_answer(attempt, question, given, now=None):
    """Autosave one answer. Idempotent: the same question overwrites its row."""
    now = now or timezone.now()
    if attempt.status != OPEN:
        raise SittingError("submitted", "الامتحان اتسلّم خلاص.")
    if attempt.seconds_left(now) <= 0:
        submit_attempt(attempt, now=now)
        raise SittingError("time_up", "انتهى وقت الامتحان، والإجابات اللي محفوظة اتسلّمت.")
    if attempt.exam.closes_at and not attempt.exam.open_now(now):
        # the manager closed the exam while this sitting was open: closing it is
        # what he meant, so the answers stop here instead of running on
        submit_attempt(attempt, now=now)
        raise SittingError("closed", "الامتحان اتقفل، والإجابات اللي محفوظة اتسلّمت.")
    # The attempt froze its question ids when it started, so this is a list
    # lookup instead of a query on every keystroke the phone saves.
    if attempt.order:
        if question.pk not in attempt.order:
            raise SittingError("not_in_exam", "السؤال ده مش في الامتحان.")
    elif not attempt.exam.paper.filter(question=question).exists():
        raise SittingError("not_in_exam", "السؤال ده مش في الامتحان.")
    answer, _created = Answer.objects.get_or_create(attempt=attempt, question=question)
    answer.given = str(given or "")[:400]
    answer.save(update_fields=["given", "saved_at"])
    return answer


def submit_attempt(attempt, now=None):
    """Hand in, mark what the machine can mark, and stop accepting answers."""
    now = now or timezone.now()
    if attempt.status != OPEN:
        return grade_attempt(attempt, final=True)
    attempt.status = SUBMITTED
    attempt.submitted_at = now
    attempt.late = attempt.seconds_left(now) <= 0
    attempt.save(update_fields=["status", "submitted_at", "late"])
    return grade_attempt(attempt, final=True)


def resume_state(attempt, now=None):
    """What the phone needs to carry on: the questions, what is saved, and the clock.

    The answer key is never part of this: it stays on the server.
    """
    now = now or timezone.now()
    if attempt.status == OPEN and attempt.seconds_left(now) <= 0:
        submit_attempt(attempt, now=now)
    saved = {row.question_id: row.given for row in attempt.answers.all()}
    rows = []
    paper = {row.question_id: row for row in attempt.exam.paper.select_related("question")}
    for question_id in (attempt.order or list(paper.keys())):
        row = paper.get(question_id)
        if row is None:
            continue
        question = row.question
        rows.append({
            "id": question.pk,
            "text": question.text,
            "kind": question.kind_code,
            "choices": list(question.choices or []),
            "points": str(row.points),
            "given": saved.get(question.pk, ""),
        })
    return {
        "attempt": attempt.pk,
        "status": attempt.status_code,
        "seconds_left": attempt.seconds_left(now),
        "deadline": attempt.deadline_at.isoformat(),
        "late": attempt.late,
        "score": None if attempt.score is None else str(attempt.score),
        "questions": rows,
    }
