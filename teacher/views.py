from django.shortcuts import render

# Create your views here.
def teachers_page(request):
    key = services.month_key()
    rows = []
    for teacher in Teacher.objects.prefetch_related("groups"):
        rows.append(
            {
                "teacher": teacher,
                "groups": "، ".join(teacher.groups.values_list("name", flat=True)),
                "sessions": services.teacher_sessions(teacher, key),
                "due": services.teacher_due(teacher, key),
            }
        )
    return render(request, "center/teachers.html", {"rows": rows, "month_label": services.month_label(key)})


def teacher_form(request, pk=None):
    teacher = get_object_or_404(Teacher, pk=pk) if pk else None
    if request.method == "POST":
        form = TeacherForm(request.POST, instance=teacher)
        if form.is_valid():
            saved = form.save()
            messages.success(request, f"تم {'تعديل' if teacher else 'إضافة'} المدرس {saved.name}")
            return redirect("teachers")
        messages.error(request, _form_errors(form))
    else:
        form = TeacherForm(instance=teacher)
    return render(request, "center/teacher_form.html", {"form": form, "teacher": teacher})


@require_POST
@guarded
def teacher_delete(request, pk):
    teacher = get_object_or_404(Teacher, pk=pk)
    name = teacher.name
    teacher.delete()
    messages.success(request, f"تم حذف المدرس {name}")
    return redirect("teachers")

