"""Copying, upgrading and putting back the file of each center.

Every one of these actions touches a whole center, so each one leaves a way
back: a copy is taken before anything changes, and a file is checked against
the center it claims to be before it is touched at all.
"""
import hashlib
import json
import os
import shutil
from pathlib import Path

from django.utils import timezone

from control import services

MANIFEST_NAME = "manifest.json"
MANIFEST_VERSION = 1


def stamp(now=None):
    return (now or timezone.now()).strftime("%Y%m%d-%H%M%S")


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 256), b""):
            digest.update(block)
    return digest.hexdigest()


def backups_dir(base=None):
    folder = services.centers_dir(base) / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def safety_copy(path, base=None, now=None):
    """A byte-for-byte copy of a center's file, kept where backups live."""
    path = Path(path)
    folder = backups_dir(base)
    target = folder / f"{path.stem}-{stamp(now)}.sqlite3"
    counter = 1
    while target.exists():
        counter += 1
        target = folder / f"{path.stem}-{stamp(now)}-{counter}.sqlite3"
    shutil.copyfile(path, target)
    return target


def put_back(copy, path):
    """Replace a file with a copy of itself, in one step, never half written."""
    path = Path(path)
    temporary = path.with_name(path.name + ".putback")
    shutil.copyfile(copy, temporary)
    os.replace(temporary, path)


def identity_problem(path, slug):
    """Empty when the file is this center's own, otherwise what is wrong with it."""
    inside = services.identity_of(path)
    if not inside:
        return "الملف مفيهوش علامة سنتر، مش هلمسه."
    if inside != slug:
        return f"الملف ده بتاع سنتر تاني ({inside})، مش {slug}."
    return ""
