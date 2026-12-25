"""One folder holding a copy of every center, and a list saying what is inside.

The list (the manifest) carries the fingerprint of each file and the center it
belongs to, so a folder that was tampered with or mixed up is refused on the
way back in.
"""
import json
from pathlib import Path

from django.utils import timezone

from control import files, services

MANIFEST_NAME = files.MANIFEST_NAME


class ArchiveError(Exception):
    """The folder is not a backup, or not this center's backup."""


def _entry(path, name, slug, identity):
    return {
        "name": name,
        "file": path.name,
        "slug": slug,
        "identity": identity,
        "sha256": files.sha256_of(path),
        "size": path.stat().st_size,
    }


def backup_all(centers, folder, control_path=None, now=None):
    """Copy every center into one folder, then write the manifest.

    A center whose file is missing or is not its own stops the backup: a folder
    that silently misses a center is worse than no backup at all.
    """
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    entries = []
    for center in centers:
        source = Path(center.path)
        if not source.exists():
            raise ArchiveError(f"{center.name}: ملف السنتر مش موجود ({source}).")
        problem = files.identity_problem(source, center.slug)
        if problem:
            raise ArchiveError(f"{center.name}: {problem}")
        target = folder / f"{center.slug}.sqlite3"
        target.write_bytes(source.read_bytes())
        entries.append(_entry(target, center.name, center.slug, center.slug))
    control = None
    if control_path:
        source = Path(control_path)
        if not source.exists():
            raise ArchiveError("ملف التحكم مش موجود.")
        target = folder / source.name
        target.write_bytes(source.read_bytes())
        control = _entry(target, "ملف التحكم", "", "")
    manifest = {
        "version": files.MANIFEST_VERSION,
        "created_at": (now or timezone.now()).isoformat(),
        "centers": entries,
        "control": control,
    }
    (folder / MANIFEST_NAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return manifest


def read_manifest(folder):
    path = Path(folder) / MANIFEST_NAME
    if not path.exists():
        raise ArchiveError("مفيش ملف قائمة في الفولدر ده، مش نسخة احتياطية.")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ArchiveError(f"قائمة النسخة مش مقروءة: {error}")
    if manifest.get("version") != files.MANIFEST_VERSION:
        raise ArchiveError("النسخة دي معمولة بإصدار تاني من البرنامج.")
    return manifest


def verified_entries(folder, manifest):
    """The manifest rows whose file is really there and really unchanged."""
    folder = Path(folder)
    for entry in manifest.get("centers", []):
        path = folder / entry["file"]
        if not path.exists():
            raise ArchiveError(f"{entry['name']}: الملف مش موجود في النسخة.")
        if files.sha256_of(path) != entry["sha256"]:
            raise ArchiveError(f"{entry['name']}: الملف اتغيّر بعد ما اتاخدت النسخة.")
        if services.identity_of(path) != entry["slug"]:
            raise ArchiveError(f"{entry['name']}: جوه الملف سنتر تاني.")
        yield entry, path
