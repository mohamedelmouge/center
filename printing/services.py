"""Printing a document, and remembering what happened."""
from __future__ import annotations

import logging

from django.utils import timezone

from printing import ipp
from printing import pdf
from printing.models.job import PrintJob
from printing.models.printer import Printer

logger = logging.getLogger(__name__)


def print_document(document, title, document_type="", printer=None):
    """Send a PDF to a printer. Returns the job, which says whether it worked.

    Nothing here raises at the caller: a printer that is off is an everyday
    event, so the job comes back failed with a reason and the document stays
    with it to be sent again.
    """
    target = printer or Printer.for_document(document_type)
    job = PrintJob(
        printer=target,
        printer_name=target.name if target else "",
        document_type=document_type,
        title=title,
    )
    if target is None:
        job.status = PrintJob.FAILED
        job.error = "مفيش طابعة متظبطة. ضيف طابعة من الإعدادات الأول."
        job.save()
        return job
    try:
        ipp.send(target, title, document)
    except ipp.PrintError as problem:
        job.status = PrintJob.FAILED
        job.error = str(problem)
        target.last_error = str(problem)
        target.save(update_fields=["last_error"])
    except Exception as problem:            # a printer must never take a screen down
        logger.exception("print failed")
        job.status = PrintJob.FAILED
        job.error = str(problem)
        target.last_error = str(problem)
        target.save(update_fields=["last_error"])
    else:
        job.status = PrintJob.SENT
        job.error = ""
        target.last_error = ""
        target.last_ok_at = timezone.now()
        target.save(update_fields=["last_error", "last_ok_at"])
    job.save()
    return job


def test_print(printer):
    """The settings screen's test button: a real page through the real path."""
    return print_document(pdf.test_page(), "ورقة تجربة", document_type="", printer=printer)


def recent(limit=20):
    return PrintJob.objects.all()[:limit]
