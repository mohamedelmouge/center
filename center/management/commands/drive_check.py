"""Is the Drive side of the logo upload ready on this machine?

    python manage.py drive_check
    python manage.py drive_check --publish

It says what the server is missing, which email the Drive folder has to be
shared with, and - with --publish - sends the logo that is still sitting on
this machine up to Drive and deletes it here once Drive has it. Nothing is
changed without --publish.
"""
from django.core.management.base import BaseCommand

from center.models.center import Center
from center.theme import drive
from center.theme import logo as theme_logo


class Command(BaseCommand):
    help = "اتأكد إن الدرايف متظبط، ولو في لوجو على السيرفر ارفعه وامسحه من هنا"

    def add_arguments(self, parser):
        parser.add_argument(
            "--publish",
            action="store_true",
            help="Send the logo on this machine to Drive and delete the copy here.",
        )

    def handle(self, *args, **options):
        ready, reason = drive.status()
        self.stdout.write("الدرايف: " + ("متظبط" if ready else "مش متظبط"))
        if not ready:
            self.stdout.write("السبب: %s" % reason)
        folder = drive.folder_id()
        if folder:
            self.stdout.write("الفولدر: %s" % folder)
        account = drive.account_email()
        if account:
            self.stdout.write("الفولدر لازم يكون متشارك مع: %s" % account)

        center = Center.get()
        report = theme_logo.stored(center)
        self.stdout.write("اللوجو دلوقتي: %s" % report["message"])
        if report["where"] == "server" and report["error"]:
            self.stdout.write("آخر خطأ: %s" % report["error"])

        if not options["publish"]:
            if report["where"] == "server":
                self.stdout.write("للرفع على الدرايف: python manage.py drive_check --publish")
            return

        if not ready:
            self.stderr.write("مش هينفع أرفع والدرايف مش متظبط.")
            return
        if not (center.logo_small_name or center.logo_large_name):
            self.stdout.write("مفيش لوجو على السيرفر يترفع.")
            return
        problem = theme_logo.publish(center)
        center.save(update_fields=theme_logo.FIELDS)
        if problem:
            self.stderr.write("الرفع فشل: %s" % problem)
            return
        theme_logo.drop_server_copy(center)
        self.stdout.write("اترفع على الدرايف، والنسخة اللي على السيرفر اتمسحت.")
