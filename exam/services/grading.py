"""Marking an attempt: what the machine can do, and what is left for a person."""
from decimal import Decimal

from exam.models.answer import Answer
from exam.models.attempt import GRADED
from exam.models.attempt import SUBMITTED
from exam.models.question import AUTO_KINDS


def grade_attempt(attempt, final=False):
    """Mark every answer the machine can mark, then total what is there.

    A short answer keeps `awarded = None` until a teacher marks it, and the
    attempt stays "submitted" instead of "graded" so the manager's list shows
    what still needs a person.
    """
    waiting = 0
    for answer in attempt.answers.select_related("question"):
        if answer.question.kind in AUTO_KINDS:
            answer.grade()
            answer.save(update_fields=["awarded", "auto", "saved_at"])
        elif answer.awarded is None:
            waiting += 1
    total = sum((row.awarded or Decimal("0") for row in attempt.answers.all()), Decimal("0"))
    attempt.score = total
    attempt.total = attempt.exam.paper_total()
    if final and waiting == 0:
        attempt.status = GRADED
    elif attempt.status == SUBMITTED:
        attempt.status = SUBMITTED
    attempt.save(update_fields=["score", "total", "status"])
    return {"score": total, "waiting": waiting}


def mark_question(attempt, question, awarded, by=None):
    """A teacher's mark for one answer, which is what closes a short answer.

    The mark is checked here as well as on the screen: a mark outside the
    question's own points would make the attempt's total wrong - a score above
    the paper, or a negative one - whichever screen sent it.
    """
    value = Decimal(str(awarded))
    limit = attempt.paper_points(question.pk)
    if value < 0 or value > limit:
        raise ValueError(f"الدرجة لازم تكون بين 0 و {limit}")
    answer, _created = Answer.objects.get_or_create(attempt=attempt, question=question)
    answer.awarded = value
    answer.auto = False
    answer.save(update_fields=["awarded", "auto", "saved_at"])
    return grade_attempt(attempt, final=True)
