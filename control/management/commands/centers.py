"""Every center's file, from one place: upgrade it, copy it, put it back."""
from django.core.management.base import BaseCommand, CommandError
from django.db import connections

from control import archive, files, restore, upgrade
from control.models import CenterFile


class Command(BaseCommand):
    help = "تحديث ملفات السناتر، وأخذ نسخة احتياطية منها، ورجّاعها."

    def add_arguments(self, parser):
        actions = parser.add_subparsers(dest="action", required=True)
        migrate = actions.add_parser("migrate", help="يحدّث كل ملف لآخر جداول")
        migrate.add_argument("slugs", nargs="*", help="سناتر بعينها، أو سيبها فاضية للكل")
        backup = actions.add_parser("backup", help="نسخة احتياطية من كل السناتر")
        backup.add_argument("--out", default="", help="الفولدر اللي تتكتب فيه النسخة")
        back = actions.add_parser("restore", help="يرجّع السناتر من نسخة")
        back.add_argument("folder")
        back.add_argument("--slug", action="append", default=[], help="سنتر واحد أو أكتر")

    def handle(self, *args, **options):
        try:
            getattr(self, "do_" + options["action"])(**options)
        except archive.ArchiveError as error:
            raise CommandError(str(error))

    def chosen(self, slugs):
        rows = list(CenterFile.objects.order_by("name"))
        if not slugs:
            return rows
        wanted = set(slugs)
        picked = [row for row in rows if row.slug in wanted]
        missing = wanted - {row.slug for row in picked}
        if missing:
            raise CommandError("سناتر مش موجودة: " + ", ".join(sorted(missing)))
        return picked

    def do_migrate(self, slugs=(), **options):
        results = upgrade.migrate_all(self.chosen(slugs))
        for row in results:
            self.stdout.write(f"{'✔' if row['ok'] else '✘'} {row['name']} ({row['slug']}): {row['message']}")
        bad = upgrade.failed(results)
        if bad:
            raise CommandError(f"{len(bad)} سنتر ماحدّثش، والباقي تمام.")
        self.stdout.write(f"اتحدّث {len(results)} سنتر.")

    def do_backup(self, out="", **options):
        folder = out or files.backups_dir() / ("backup-" + files.stamp())
        control_path = connections.databases["control"]["NAME"]
        manifest = archive.backup_all(CenterFile.objects.order_by("name"), folder, control_path)
        self.stdout.write(f"النسخة في: {folder}")
        self.stdout.write(f"{len(manifest['centers'])} سنتر + ملف التحكم.")

    def do_restore(self, folder, slug=(), **options):
        results = restore.restore_all(folder, CenterFile.objects.order_by("name"), only=slug)
        for row in results:
            self.stdout.write(f"{'✔' if row['ok'] else '✘'} {row['name']} ({row['slug']}): {row['message']}")
        if any(not row["ok"] for row in results):
            raise CommandError("فيه سنتر مااترجعش.")
