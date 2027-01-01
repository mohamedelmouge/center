"""Building a paper: which questions are on the exam, in what order, for how many marks."""
from decimal import Decimal
from decimal import InvalidOperation

from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center.access.guards import guarded
from exam.models.exam import Exam
from exam.models.paper import PaperQuestion
from exam.models.question import Question


def builder(request, pk):
    exam = get_object_or_404(Exam.objects.select_related("group__subject"), pk=pk)
    if request.method == "POST":
        return _save_paper(request, exam)
    used = set(exam.paper.values_list("question_id", flat=True))
    available = Question.objects.filter(active=True).exclude(pk__in=used).select_related("group__subject")
    if exam.group_id:
        available = available.filter(group_id=exam.group_id) | available.filter(group__isnull=True)
    return render(request, "manager/exams/builder.html", {
        "exam": exam,
        "rows": exam.paper.select_related("question"),
        "available": available.order_by("text")[:200],
    })


def _save_paper(request, exam):
    """Add one question, or re-save the order and marks of the whole paper."""
    action = (request.POST.get("action") or "add").strip()
    if action == "add":
        question = get_object_or_404(Question, pk=request.POST.get("question"))
        # The screen only offers this group's questions and the active general
        # ones; a POST has to hold to the same rule.
        if not question.active:
            messages.error(request, "السؤال ده مش مفعّل.")
            return redirect("exam_builder", pk=exam.pk)
        if exam.group_id and question.group_id and question.group_id != exam.group_id:
            messages.error(request, "السؤال ده لمجموعة تانية.")
            return redirect("exam_builder", pk=exam.pk)
        points = _points(request.POST.get("points"), question.points)
        order = (exam.paper.count() or 0) + 1
        PaperQuestion.objects.get_or_create(
            exam=exam, question=question, defaults={"order": order, "points": points},
        )
        messages.success(request, "السؤال اتضاف للامتحان")
        return redirect("exam_builder", pk=exam.pk)

    saved = 0
    problems = []
    for row in exam.paper.all():
        raw_order = (request.POST.get(f"order_{row.pk}") or "").strip()
        raw_points = (request.POST.get(f"points_{row.pk}") or "").strip()
        if raw_order.isdigit():
            row.order = int(raw_order)
        points = _points(raw_points, row.points)
        if points is None:
            problems.append(f"درجة غير صحيحة للسؤال {row.question_id}")
            continue
        row.points = points
        row.save(update_fields=["order", "points"])
        saved += 1
    if saved:
        messages.success(request, f"اتحفظ {saved} سؤال")
    for problem in problems:
        messages.error(request, problem)
    return redirect("exam_builder", pk=exam.pk)


@require_POST
@guarded
def remove_question(request, pk, question_pk):
    exam = get_object_or_404(Exam, pk=pk)
    PaperQuestion.objects.filter(exam=exam, question_id=question_pk).delete()
    messages.success(request, "السؤال اتشال من الامتحان")
    return redirect("exam_builder", pk=exam.pk)


def _points(raw, fallback):
    text = str(raw or "").strip()
    if not text:
        return fallback
    try:
        value = Decimal(text)
    except (InvalidOperation, ValueError):
        return None
    if value < 0 or value > Decimal("100"):
        return None
    return value
