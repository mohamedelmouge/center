"""Send the assistants' month-end notice.

    python manage.py assistant_month_notice

The app and the portal also run this themselves when a manager opens them, so
a center that never sets up a scheduler still gets the notice. This command is
for the machine that runs a nightly job: it is idempotent and announces each
finished month once.
"""
from django.core.management.base import BaseCommand

from ... import services


class Command(BaseCommand):
    help = "إرسال إشعار حضور المساعدين لكل شهر خلص (مرة واحدة لكل مساعد في الشهر)"

    def handle(self, *args, **options):
        created = services.ensure_assistant_month_notices()
        if not created:
            self.stdout.write("مفيش شهور جديدة محتاجة إشعار.")
            return
        for notice in created:
            self.stdout.write(self.style.SUCCESS("%d — %s" % (notice.seq, notice.title)))
