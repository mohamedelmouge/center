"""The printers screen: the list, adding and editing, and the test button."""
from django.contrib import messages
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from center.access.guards import management_required
from printing import services
from printing.forms import PrinterForm
from printing.models.job import PrintJob
from printing.models.printer import Printer


@management_required
def printers_page(request):
    form = PrinterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تم حفظ الطابعة")
        return redirect("printers")
    if request.method == "POST":
        messages.error(request, "راجع البيانات: " + " · ".join(
            message for errors in form.errors.values() for message in errors
        ))
    return render(request, "printing/printers.html", {
        "form": form,
        "printers": Printer.objects.all(),
        "jobs": services.recent(10),
        "heading": "الطابعات",
    })


@management_required
def printer_edit(request, pk):
    printer = get_object_or_404(Printer, pk=pk)
    form = PrinterForm(request.POST or None, instance=printer)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تم تعديل الطابعة")
        return redirect("printers")
    return render(request, "printing/printer_form.html", {
        "form": form,
        "printer": printer,
        "heading": "تعديل طابعة",
    })


@management_required
@require_POST
def printer_delete(request, pk):
    printer = get_object_or_404(Printer, pk=pk)
    printer.delete()
    messages.success(request, "تم مسح الطابعة")
    return redirect("printers")


@management_required
@require_POST
def printer_test(request, pk):
    printer = get_object_or_404(Printer, pk=pk)
    job = services.test_print(printer)
    if job.status == PrintJob.SENT:
        messages.success(request, "وصلت للطابعة. لو مفيش ورقة طلعت، راجع الطابعة نفسها.")
    else:
        messages.error(request, "الطبع فشل: " + (job.error or "سبب غير معروف"))
    return redirect("printers")


@management_required
@require_POST
def print_card(request, pk):
    """Print one student's card on the card printer."""
    from django.shortcuts import get_object_or_404 as _get
    from printing import documents
    from student.models.student import Student

    student = _get(Student, pk=pk)
    from printing import pdf

    try:
        document = documents.card(student)
    except pdf.PdfUnavailable as problem:
        messages.error(request, str(problem))
        return redirect(request.META.get("HTTP_REFERER") or "printers")
    job = services.print_document(document, "كارت %s" % student.name, document_type="card")
    _report(request, job)
    return redirect(request.META.get("HTTP_REFERER") or "printers")


@management_required
@require_POST
def print_statement(request, pk):
    """Print one student's statement on A4."""
    from center import services as center_services
    from django.shortcuts import get_object_or_404 as _get
    from printing import documents
    from student.models.student import Student

    student = _get(Student, pk=pk)
    from printing import pdf

    try:
        document = documents.statement(student, center_services.month_key())
    except pdf.PdfUnavailable as problem:
        messages.error(request, str(problem))
        return redirect(request.META.get("HTTP_REFERER") or "printers")
    job = services.print_document(
        document,
        "كشف %s" % student.name,
        document_type="report",
    )
    _report(request, job)
    return redirect(request.META.get("HTTP_REFERER") or "printers")


def _report(request, job):
    if job.status == PrintJob.SENT:
        messages.success(request, "اتبعتت للطابعة")
        return job
    # The printer is on the center's network, not necessarily on the server's:
    # keep the document so the phone (or the print service) can send it.
    if not job.document:
        messages.error(request, "الطبع فشل: " + (job.error or "سبب غير معروف"))
        return job
    queued = services.queue_document(
        job.document.read(),
        job.title,
        document_type=job.document_type,
        requested_by=getattr(request.user, "username", ""),
    )
    messages.warning(
        request,
        "الطابعة مش متاحة من السيرفر (%s). المستند اتحفظ في الانتظار، وتطبيق الموبايل أو خدمة الطبع هتبعتها."
        % (job.error or "سبب غير معروف"),
    )
    return queued
