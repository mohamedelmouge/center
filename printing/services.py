"""Printing a document, and remembering what happened."""
from __future__ import annotations

import logging
import re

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
    from django.core.files.base import ContentFile

    # keep the page with the job: if the printer is not reachable from here, a
    # device on the center's network can still send it
    job.document.save("%s/%s.pdf" % (_folder(), _safe_name(title)), ContentFile(document), save=False)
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


def _safe_name(title):
    """A file name made from a title: letters, digits and dashes only.

    A student's name is typed by the manager and can hold a slash or a dot-dot,
    and a path built from it either lands in a folder nobody meant or is refused
    outright by the storage layer - a page that cannot be printed for a reason
    that has nothing to do with the printer.
    """
    cleaned = re.sub(r"[^\w\- ]+", "_", str(title or "").strip(), flags=re.UNICODE)
    cleaned = " ".join(cleaned.split())[:40].strip("_ ")
    return cleaned or "print"


def _folder():
    """One folder per center, so a shared media folder does not mix them."""
    from control import current

    return current.get_alias() or "local"


def recent(limit=20):
    return PrintJob.objects.all()[:limit]


def queue_document(document, title, document_type="", requested_by=""):
    """Hold a document for a device that can actually reach the printer.

    This is the path used when the server is on the internet: it can draw the
    page but it cannot open a socket to 192.168.x.x, so the phone (or the
    print service on the center's own PC) takes the file from here and sends it
    on the local network.
    """
    from django.core.files.base import ContentFile

    job = PrintJob(
        document_type=document_type,
        title=title,
        status=PrintJob.QUEUED,
        requested_by=requested_by,
    )
    job.document.save("%s/%s.pdf" % (_folder(), _safe_name(title)), ContentFile(document), save=False)
    job.save()
    return job


def finish(job, ok, error=""):
    """Record what the device said happened."""
    job.status = PrintJob.SENT if ok else PrintJob.FAILED
    job.error = "" if ok else (error or "الطبع فشل")
    if ok:
        job.printed_at = timezone.now()
    job.save(update_fields=["status", "error", "printed_at"])
    return job


def waiting(limit=10):
    """Queued jobs, oldest first: what a device should pick up next."""
    return list(PrintJob.objects.filter(status=PrintJob.QUEUED).order_by("created_at")[:limit])


def print_here(job):
    """Print a queued job from this machine (the center's own PC or laptop)."""
    printer = Printer.for_document(job.document_type)
    if printer is None:
        return finish(job, False, "مفيش طابعة متظبطة على السيرفر ده.")
    job.printer = printer
    job.printer_name = printer.name
    job.save(update_fields=["printer", "printer_name"])
    try:
        ipp.send(printer, job.title, job.document.read())
    except ipp.PrintError as problem:
        printer.last_error = str(problem)
        printer.save(update_fields=["last_error"])
        return finish(job, False, str(problem))
    printer.last_error = ""
    printer.last_ok_at = timezone.now()
    printer.save(update_fields=["last_error", "last_ok_at"])
    return finish(job, True)
