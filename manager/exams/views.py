from decimal import Decimal
from decimal import InvalidOperation

from django.contrib import messages
from django.db import transaction
from django.db.models import Avg
from django.db.models import Count
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center import services
from center.access.guards import guarded
from exam.models.exam import Exam
from exam.models.grade import Grade
from center.views import _form_errors
from exam.forms import ExamForm

def exams_page(request):
    exams = (
        Exam.objects.select_related("group__subject")
        .annotate(graded=Count("grades"), average=Avg("grades__score"))
        .order_by("-date", "-id")
    )
    grades = Grade.objects.select_related("student__group__subject", "exam__group__subject").order_by("-id")[:40]
    return render(request, "manager/exams/exams.html", {"exams": exams, "grades": grades})


def exam_form(request):
    if request.method == "POST":
        form = ExamForm(request.POST)
        if form.is_valid():
            exam = form.save()
            messages.success(request, f"تم إنشاء امتحان {exam.title}")
            return redirect("exam_grades", pk=exam.pk)
        messages.error(request, _form_errors(form))
    else:
        form = ExamForm()
    return render(request, "manager/exams/exam_form.html", {"form": form})


def exam_grades(request, pk):
    exam = get_object_or_404(Exam.objects.select_related("group__subject"), pk=pk)
    students = services.students_in_group(exam.group)
    if request.method == "POST":
        saved = 0
        problems = []
        with transaction.atomic():
            for student in students:
                raw = (request.POST.get(f"score_{student.pk}") or "").strip()
                if raw == "":
                    Grade.objects.filter(exam=exam, student=student).delete()
                    continue
                try:
                    score = Decimal(raw)
                except (InvalidOperation, ValueError):
                    problems.append(f"{student.name}: درجة غير صحيحة")
                    continue
                if score < 0 or score > exam.max_score:
                    problems.append(f"{student.name}: الدرجة لازم تكون بين 0 و {exam.max_score}")
                    continue
                Grade.objects.update_or_create(exam=exam, student=student, defaults={"score": score})
                saved += 1
        if saved:
            messages.success(request, f"تم حفظ {saved} درجة")
        for problem in problems:
            messages.error(request, problem)
        if not saved and not problems:
            messages.info(request, "مفيش درجات اتسجلت")
        return redirect("exam_grades", pk=exam.pk)
    existing = {grade.student_id: grade for grade in Grade.objects.filter(exam=exam)}
    rows = [{"student": student, "grade": existing.get(student.pk)} for student in students]
    return render(request, "manager/exams/grades.html", {"exam": exam, "rows": rows})


@require_POST
@guarded
def exam_delete(request, pk):
    exam = get_object_or_404(Exam, pk=pk)
    title = exam.title
    exam.delete()
    messages.success(request, f"تم حذف امتحان {title}")
    return redirect("exams")
