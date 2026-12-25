"""Bringing every center's file up to the current tables.

One center at a time: a copy is taken first, the file is checked to be that
center's own, and if the upgrade fails the copy goes back, so a center is never
left half upgraded.
"""
from pathlib import Path

from control import files, services


def _run_migrate(center):
    from django.core.management import call_command

    alias = services.register_alias(center.slug)
    call_command("migrate", database=alias, verbosity=0, interactive=False)


def result(center, ok, message, copy=None):
    return {"slug": center.slug, "name": center.name, "ok": ok, "message": message, "copy": str(copy or "")}


def migrate_one(center, base=None, run=None):
    path = Path(center.path)
    if not path.exists():
        return result(center, False, "ملف السنتر مش موجود.")
    problem = files.identity_problem(path, center.slug)
    if problem:
        return result(center, False, problem)
    copy = files.safety_copy(path, base)
    try:
        (run or _run_migrate)(center)
    except Exception as error:
        files.put_back(copy, path)
        return result(center, False, f"فشل التحديث ورجّعت النسخة القديمة: {error}", copy)
    return result(center, True, "اتحدّث تمام.", copy)


def migrate_all(centers, base=None, run=None):
    return [migrate_one(center, base=base, run=run) for center in centers]


def failed(results):
    return [row for row in results if not row["ok"]]
