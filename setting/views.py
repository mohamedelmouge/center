from django.shortcuts import render

# Create your views here.
def settings_page(request):
    center = Center.get()
    if request.method == "POST":
        form = CenterForm(request.POST, instance=center)
        if form.is_valid():
            form.save()
            messages.success(request, "تم حفظ بيانات السنتر")
            return redirect("settings")
        messages.error(request, _form_errors(form))
    else:
        form = CenterForm(instance=center)
    base = (center.api_base or "").strip().rstrip("/")
    code = "SRV:" + base.replace("http://", "").replace("https://", "") if base else ""
    from .models import Device

    release = _release()
    install_url = request.build_absolute_uri(reverse("app_download")) if release else ""
    student_release = _student_release()
    context = {
        "form": form,
        "install_url": install_url,
        "install_version": (release or {}).get("version_name", ""),
        "install_size": round((release or {}).get("size", 0) / (1024 * 1024), 1) if release else 0,
        "student_release": student_release,
        "student_install_version": (student_release or {}).get("version_name", ""),
        "student_install_size": (
            round((student_release or {}).get("size", 0) / (1024 * 1024), 1) if student_release else 0
        ),
        "devices": list(Device.objects.all()[:100]),
        "server_code": code,
        "server_svg": barcode_svg(code) if code else "",
        "stages": Stage.objects.all(),
        "stage_form": StageForm(),
        "counts": services.counts(),
        "month_keys": _month_options(),
    }
    return render(request, "center/settings.html", context)


def _month_options():
    keys = set()
    for model in (Attendance, Payment, Expense, Revenue):
        for value in model.objects.values_list("date", flat=True)[:400]:
            if value:
                keys.add(value.strftime("%Y-%m"))
    keys.add(services.month_key())
    return sorted(keys, reverse=True)[:24]


@require_POST
@guarded
def stage_add(request):
    form = StageForm(request.POST)
    if form.is_valid():
        stage = form.save()
        messages.success(request, f"تمت إضافة المرحلة {stage.name}")
    else:
        messages.error(request, _form_errors(form))
    return redirect("settings")


@require_POST
@guarded
def stage_delete(request, pk):
    stage = get_object_or_404(Stage, pk=pk)
    name = stage.name
    stage.delete()
    messages.success(request, f"تم حذف المرحلة {name}")
    return redirect("settings")


def backup(request):
    """Download every row as JSON, so the database can be moved between machines."""
    payload = {"exported_at": services.today().isoformat(), "center": {}, "tables": {}}
    center = Center.get()
    payload["center"] = {
        "name": center.name,
        "owner": center.owner,
        "currency": center.currency,
        "phone_code": center.phone_code,
        "code_start": center.code_start,
        "demo_data": center.demo_data,
    }

    def rows(queryset, fields):
        return [{field: getattr(obj, field) for field in fields} for obj in queryset]

    payload["tables"] = {
        "stages": rows(Stage.objects.all(), ["id", "name", "sort"]),
        "teachers": rows(Teacher.objects.all(), ["id", "name", "subject", "phone", "session_pay"]),
        "groups": [
            {
                "id": group.pk,
                "name": group.name,
                "stage": group.stage.name if group.stage else "",
                "teacher": group.teacher.name if group.teacher else "",
                "weekdays": group.weekday_keys(),
                "time": group.time.strftime("%H:%M") if group.time else "",
                "sessions_per_month": group.sessions_per_month,
                "session_price": str(group.session_price),
                "monthly_fee": str(group.monthly_fee),
            }
            for group in Group.objects.prefetch_related("schedule__weekday")
        ],
        "students": [
            {
                "id": student.pk,
                "code": student.code,
                "name": student.name,
                "group": student.group.name if student.group else "",
                "phone": student.phone,
                "guardian_phone": student.guardian_phone,
                "pay_type": student.pay_type,
                "session_price": str(student.session_price),
                "monthly_fee": str(student.monthly_due),
                "paid_through": student.paid_through,
                "active": student.active,
                "subjects": [group.name for group in student.groups_list()],
            }
            for student in Student.objects.select_related("group").prefetch_related("enrollments__group")
        ],
        "enrollments": [
            {
                "student": row.student.code,
                "group": row.group.name,
                "fee": str(row.fee) if row.fee is not None else "",
                "active": row.active,
            }
            for row in Enrollment.objects.select_related("student", "group")
        ],
        "subscriptions": [
            {
                "student": row.student.code,
                "group": row.group.name if row.group_id else "",
                "month": row.month,
                "amount": str(row.amount),
                "paid_on": row.paid_on.isoformat() if row.paid_on else "",
                "sessions_allowed": row.sessions_allowed,
                "note": row.note,
            }
            for row in Subscription.objects.select_related("student", "group")
        ],
        "attendance": [
            {
                "student": row.student.name,
                "group": row.group.name if row.group else "",
                "date": row.date.isoformat(),
                "time": row.time.strftime("%H:%M") if row.time else "",
                "status": row.status,
                "collected": str(row.collected),
            }
            for row in Attendance.objects.select_related("student", "group")
        ],
        "payments": [
            {
                "student": row.student.name,
                "date": row.date.isoformat(),
                "amount": str(row.amount),
                "kind": row.kind,
                "note": row.note,
            }
            for row in Payment.objects.select_related("student")
        ],
        "exams": [
            {
                "title": exam.title,
                "group": exam.group.name,
                "date": exam.date.isoformat(),
                "max_score": str(exam.max_score),
                "grades": [
                    {"student": grade.student.name, "score": str(grade.score)}
                    for grade in exam.grades.select_related("student")
                ],
            }
            for exam in Exam.objects.select_related("group")
        ],
        "expenses": rows(Expense.objects.all(), ["date", "title", "amount", "category"]),
        "revenues": rows(Revenue.objects.all(), ["date", "title", "amount", "category"]),
    }
    for key, value in payload["tables"].items():
        for item in value:
            for field, cell in list(item.items()):
                if hasattr(cell, "isoformat"):
                    item[field] = cell.isoformat()
                elif isinstance(cell, Decimal):
                    item[field] = str(cell)
    response = HttpResponse(
        json.dumps(payload, ensure_ascii=False, indent=2), content_type="application/json; charset=utf-8"
    )
    response["Content-Disposition"] = f'attachment; filename="center-backup-{services.today():%Y-%m-%d}.json"'
    return response

@require_POST
@guarded
def load_demo(request):
    from .demo import load_demo_data

    summary = load_demo_data()
    messages.success(request, f"تم تحميل البيانات التجريبية: {summary}")
    return redirect("dashboard")


@require_POST
@guarded
def wipe(request):
    with transaction.atomic():
        # The logins that were created for students go with them; managers stay.
        student_user_ids = list(Student.objects.exclude(user=None).values_list("user_id", flat=True))
        Grade.objects.all().delete()
        Exam.objects.all().delete()
        Payment.objects.all().delete()
        Attendance.objects.all().delete()
        Student.objects.all().delete()
        Group.objects.all().delete()
        Teacher.objects.all().delete()
        Expense.objects.all().delete()
        Revenue.objects.all().delete()
        Stage.objects.all().delete()
        if student_user_ids:
            get_user_model().objects.filter(pk__in=student_user_ids).delete()
        center = Center.get()
        center.demo_data = False
        center.save(update_fields=["demo_data"])
    messages.success(request, "تم مسح كل البيانات. قاعدة البيانات فاضية دلوقتي.")
    return redirect("settings")


@require_POST
def app_publish(request):
    """Publish a new manager APK from the settings page, no file copying."""
    import hashlib
    import shutil
    import tempfile

    upload = request.FILES.get("apk")
    notes = str(request.POST.get("notes") or "").strip()[:200]
    if not upload:
        messages.error(request, "اختار ملف الـAPK الأول.")
        return redirect("settings")
    if upload.size > 120 * 1024 * 1024:
        messages.error(request, "الملف أكبر من 120 ميجا.")
        return redirect("settings")

    folder = Path(settings.MANAGER_RELEASE_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    handle, temp_path = tempfile.mkstemp(suffix=".apk")
    try:
        with open(handle, "wb") as out:
            for chunk in upload.chunks():
                out.write(chunk)
        try:
            version = _read_app_version(temp_path)
        except Exception:
            version = None
        if not version:
            messages.error(request, "الملف ده مش نسخة من تطبيق الإدارة.")
            return redirect("settings")
        current = _release()
        if current and int(current.get("version_code") or 0) >= version["version_code"]:
            messages.error(
                request,
                "النسخة المنشورة %s أحدث أو نفس الرقم (%s)." % (current.get("version_name"), version["version_code"]),
            )
            return redirect("settings")

        digest = hashlib.sha256()
        with open(temp_path, "rb") as read_back:
            for chunk in iter(lambda: read_back.read(1024 * 256), b""):
                digest.update(chunk)
        size = Path(temp_path).stat().st_size
        shutil.move(temp_path, str(folder / "manager-app.apk"))
        temp_path = ""
        info = {
            "version_code": version["version_code"],
            "version_name": version["version_name"],
            "sha256": digest.hexdigest(),
            "size": size,
            "notes": notes,
        }
        (folder / "release.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        messages.success(
            request,
            "تم نشر النسخة %s (%s ميجا). الموبايلات هتشوفها مع أول فتح للتطبيق."
            % (info["version_name"], round(size / (1024 * 1024), 1)),
        )
        return redirect("settings")
    finally:
        if temp_path and Path(temp_path).exists():
            Path(temp_path).unlink()

@require_POST
@guarded
def student_app_publish(request):
    """Publish a new student APK from the settings page: one file, one button."""
    import hashlib
    import shutil
    import tempfile

    upload = request.FILES.get("apk")
    notes = str(request.POST.get("notes") or "").strip()[:200]
    if not upload:
        messages.error(request, "اختار ملف الـAPK الأول.")
        return redirect("settings")
    if upload.size > 120 * 1024 * 1024:
        messages.error(request, "الملف أكبر من 120 ميجا.")
        return redirect("settings")

    folder = Path(settings.STUDENT_RELEASE_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    handle, temp_path = tempfile.mkstemp(suffix=".apk")
    try:
        with open(handle, "wb") as out:
            for chunk in upload.chunks():
                out.write(chunk)
        try:
            version = _read_student_app(temp_path)
        except Exception:
            version = None
        if not version:
            messages.error(request, "الملف ده مش نسخة من تطبيق الطالب.")
            return redirect("settings")
        current = _student_release()
        if current and int(current.get("version_code") or 0) >= version["version_code"]:
            messages.error(
                request,
                "النسخة المنشورة %s أحدث أو نفس الرقم (%s)." % (current.get("version_name"), version["version_code"]),
            )
            return redirect("settings")

        digest = hashlib.sha256()
        with open(temp_path, "rb") as read_back:
            for chunk in iter(lambda: read_back.read(1024 * 256), b""):
                digest.update(chunk)
        size = Path(temp_path).stat().st_size
        shutil.move(temp_path, str(folder / "student-app.apk"))
        temp_path = ""
        info = {
            "version_code": version["version_code"],
            "version_name": version["version_name"],
            "sha256": digest.hexdigest(),
            "size": size,
            "notes": notes,
        }
        (folder / "release.json").write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        messages.success(
            request,
            "تم نشر نسخة الطالب %s. كل موبايل هيعرف إن فيه تحديث أول ما يفتح التطبيق."
            % info["version_name"],
        )
        return redirect("settings")
    finally:
        if temp_path and Path(temp_path).exists():
            Path(temp_path).unlink()

