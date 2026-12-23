"""Print queued jobs from the center's own computer.

    python manage.py print_service            # keep running, printing what arrives
    python manage.py print_service --once     # print what is waiting and stop

This is the second way to reach a printer on the center's network: the server
draws the page, the phone or the panel asks for it, and this service (running
on a PC that can see the printer) does the sending. Use it when the server is
hosted outside the center and no phone is at hand.
"""
import time

from django.core.management.base import BaseCommand

from printing import services
from printing.models.job import PrintJob


class Command(BaseCommand):
    help = "طبع العمليات المستنية من الجهاز ده (لازم يكون على نفس شبكة الطابعة)"

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="اطبع اللي مستني واقف")
        parser.add_argument("--every", type=int, default=5, help="ثواني بين كل مرة")

    def handle(self, *args, **options):
        while True:
            jobs = services.waiting()
            for job in jobs:
                self.stdout.write("باطبع #%d — %s" % (job.pk, job.title))
                job = services.print_here(job)
                if job.status == PrintJob.SENT:
                    self.stdout.write(self.style.SUCCESS("تم"))
                else:
                    self.stderr.write("فشل: %s" % job.error)
            if options["once"]:
                return
            time.sleep(max(2, options["every"]))
