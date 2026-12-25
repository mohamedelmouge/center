"""Putting the files of a backup back, one center at a time.

Nothing is replaced before its copy is checked, and the file that is there now
is copied aside first, so a restore can be undone by hand.
"""
from pathlib import Path

from control import archive, files


def _result(slug, name, ok, message, copy=""):
    return {"slug": slug, "name": name, "ok": ok, "message": message, "copy": copy}


def restore_all(folder, centers, base=None, only=()):
    """centers: the rows the manifest is checked against, keyed by slug."""
    known = {center.slug: center for center in centers}
    manifest = archive.read_manifest(folder)
    wanted = set(only or [])
    results = []
    for entry, copy_path in archive.verified_entries(folder, manifest):
        slug = entry["slug"]
        if wanted and slug not in wanted:
            continue
        center = known.get(slug)
        if center is None:
            results.append(_result(slug, entry["name"], False, "السنتر ده مش مسجّل هنا، مش هحط ملفه."))
            continue
        target = Path(center.path)
        aside = ""
        if target.exists():
            aside = str(files.safety_copy(target, base))
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".restoring")
        temporary.write_bytes(copy_path.read_bytes())
        temporary.replace(target)
        results.append(_result(slug, center.name, True, "اتحطّت نسخته.", aside))
    if not results:
        raise archive.ArchiveError("مفيش سنتر في النسخة يترجع.")
    return results
