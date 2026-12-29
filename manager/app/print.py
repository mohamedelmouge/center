"""Printing from the phone: the server draws the page, the phone sends it.

A server on the internet cannot open a connection to a printer on the center's
own network (192.168.x.x is not routable from outside), so the job has to be
handed to something that is on that network. The phone is: it takes the PDF
from here and sends it to the printer itself, then reports what happened.
"""

from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.views.decorators.http import require_POST

from api.json import error as _error
from api.json import json_response as _json
from manager.app.base import _body
from manager.app.base import api_manager
from printing import documents
from printing import pdf
from printing import services
from printing.models.job import PrintJob
from printing.models.printer import Printer


def _document(kind, pk):
    """The PDF for one document, or (None, message for the phone)."""
    try:
        return _build_document(kind, pk)
    except pdf.PdfUnavailable as problem:
        # The machine cannot draw a PDF (reportlab/Pillow will not load). The
        # phone gets a sentence it can show, not a broken request.
        return None, str(problem)


def _build_document(kind, pk):
    from payment.models.payment import Payment
    from student.models.student import Student

    if kind == "card":
        student = Student.objects.filter(pk=pk).first()
        if student is None:
            return None, "الطالب مش موجود."
        return documents.card(student), "كارت %s" % student.name
    if kind == "statement":
        student = Student.objects.filter(pk=pk).first()
        if student is None:
            return None, "الطالب مش موجود."
        from center import services as center_services
        return documents.statement(student, center_services.month_key()), "كشف %s" % student.name
    if kind == "receipt":
        payment = Payment.objects.filter(pk=pk).select_related("student", "group").first()
        if payment is None:
            return None, "الدفعة مش موجودة."
        return documents.receipt(payment), "إيصال %s" % payment.student.name
    return None, "نوع المستند مش معروف."


@csrf_exempt
@require_POST
@api_manager
def create_job(request):
    """Draw the page and hold it for this phone to send to the printer."""
    body = _body(request) or {}
    kind = str(body.get("kind") or "").strip()
    try:
        pk = int(body.get("id") or 0)
    except (TypeError, ValueError):
        return _error("طلب غير صالح.", 400, "bad_id")
    document, title = _document(kind, pk)
    if document is None:
        return _error(title, 404, "not_found")
    job = services.queue_document(
        document, title, document_type=kind, requested_by=getattr(request.user, "username", "")
    )
    printers = [
        {
            "id": printer.pk,
            "name": printer.name,
            "host": printer.host,
            "port": printer.port,
            "protocol": printer.protocol,
            "path": printer.path,
            "default": printer.is_default,
            "document_type": printer.document_type,
        }
        for printer in Printer.objects.filter(active=True)
    ]
    return _json({
        "job": job.pk,
        "title": job.title,
        "size": job.document.size if job.document else 0,
        "printers": printers,
    })


@require_http_methods(["GET"])
@api_manager
def job_file(request, pk):
    """The PDF itself, for the phone to send to the printer."""
    job = PrintJob.objects.filter(pk=pk).first()
    if job is None or not job.document:
        return _error("المستند مش موجود.", 404, "not_found")
    response = HttpResponse(job.document.read(), content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="%s.pdf"' % (job.pk,)
    return response


@csrf_exempt
@require_POST
@api_manager
def job_result(request, pk):
    """What the phone's print attempt ended with."""
    job = PrintJob.objects.filter(pk=pk).first()
    if job is None:
        return _error("العملية مش موجودة.", 404, "not_found")
    body = _body(request) or {}
    ok = bool(body.get("ok"))
    job = services.finish(job, ok, str(body.get("error") or ""))
    return _json({"status": job.status, "error": job.error})
