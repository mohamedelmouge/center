"""Delete notifications that have served their purpose.

    python manage.py purge_notices
    python manage.py purge_notices --dry-run

The manager portal and the manager app also run this themselves when the
dashboard opens, so a center that never sets up a scheduler still stays clean.
This command is for the machine that runs a nightly job.
"""
from django.core.management.base import BaseCommand

from ... import services


class Command(BaseCommand):
    help = "مسح الإشعارات المقروءة بعد مهلة، وأي إشعار أقدم من الحد الأقصى"

    def add_arguments(self, parser):
        parser.add_argument("--grace-hours", type=int, default=None, help="How long a read notice is kept.")
        parser.add_argument("--max-days", type=int, default=None, help="Maximum age of any notice.")
        parser.add_argument("--dry-run", action="store_true", help="Say what would go, delete nothing.")

    def handle(self, *args, **options):
        read_count, expired_count = services.purge_notices(
            grace=options["grace_hours"],
            max_days=options["max_days"],
            dry_run=options["dry_run"],
        )
        prefix = "dry run: " if options["dry_run"] else ""
        self.stdout.write(
            "%s%d مقروءة قديمة، %d أقدم من الحد الأقصى" % (prefix, read_count, expired_count)
        )
