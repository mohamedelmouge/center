"""Results of an online exam, and the marking a person still has to do."""
from decimal import Decimal
from decimal import InvalidOperation

from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center.access.guards import guarded
from exam.models.attempt import Attempt
from exam.models.exam import Exam
from exam.models.question import Question
from exam.services.grading import mark_question


def results(request, pk):
    exam = get_object_or_404(Exam.objects.select_related("group"), pk=pk)
    rows = exam.attempts.select_related("student").order_by("-score", "student__name")
    waiting = sum(1 for row in rows if row.status == "submitted")
    return render(request, "manager/exams/results.html", {
        "exam": exam, "rows": rows, "waiting": waiting,
    })


def attempt_detail(request, pk):
    attempt = get_object_or_404(
        Attempt.objects.select_related("exam", "student"), pk=pk)
    if request.method == "POST":
        return _mark(request, attempt)
    answers = attempt.answers.select_related("question").order_by("question_id")
    paper = {row.question_id: row for row in attempt.exam.paper.all()}
    rows = [{"answer": answer, "points": paper.get(answer.question_id)} for answer in answers]
    return render(request, "manager/exams/attempt.html", {
        "attempt": attempt, "rows": rows,
    })


def _mark(request, attempt):
    saved = 0
    problems = []
    for answer in attempt.answers.select_related("question"):
        raw = (request.POST.get(f"mark_{answer.pk}") or "").strip()
        if raw == "":
            continue
        try:
            value = Decimal(raw)
        except (InvalidOperation, ValueError):
            problems.append(f"درجة غير صحيحة: {answer.question_id}")
            continue
        limit = attempt.paper_points(answer.question_id)
        if value < 0 or value > limit:
            problems.append(f"الدرجة لازم تكون بين 0 و {limit}")
            continue
        mark_question(attempt, answer.question, value, by=request.user)
        saved += 1
    attempt.refresh_from_db()
    if saved:
        messages.success(request, f"اتصحح {saved} إجابة. درجة الامتحان: {attempt.score} / {attempt.total}")
    for problem in problems:
        messages.error(request, problem)
    if not saved and not problems:
        messages.info(request, "مفيش إجابات محتاجة تصحيح")
    return redirect("exam_attempt", pk=attempt.pk)
