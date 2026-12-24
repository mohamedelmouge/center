"""The question bank: what the manager can ask, and the right answer to each."""
from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center.access.guards import guarded
from center.views import _form_errors
from exam.forms import QuestionForm
from exam.models.question import Question
from groupe.models import Group


def bank(request):
    group_id = (request.GET.get("group") or "").strip()
    rows = Question.objects.select_related("group__subject", "teacher__subject")
    if group_id.isdigit():
        rows = rows.filter(group_id=int(group_id))
    return render(request, "manager/exams/bank.html", {
        "rows": rows.order_by("-created_at", "-id")[:300],
        "groups": Group.objects.order_by("subject__name"),
        "group_id": group_id,
    })


def question_form(request, pk=None):
    question = get_object_or_404(Question, pk=pk) if pk else None
    if request.method == "POST":
        form = QuestionForm(request.POST, instance=question)
        if form.is_valid():
            saved = form.save()
            messages.success(request, "السؤال اتحفظ" if pk else "السؤال اتضاف للبنك")
            return redirect("question_edit", pk=saved.pk)
        messages.error(request, _form_errors(form))
    else:
        form = QuestionForm(instance=question)
    return render(request, "manager/exams/question_form.html", {"form": form, "question": question})


@require_POST
@guarded
def question_delete(request, pk):
    question = get_object_or_404(Question, pk=pk)
    if question.papers.exists():
        messages.error(request, "السؤال ده على امتحان، شيله من الامتحان الأول.")
        return redirect("question_bank")
    question.delete()
    messages.success(request, "السؤال اتحذف")
    return redirect("question_bank")
