"""Copying and upgrading whole centers, without ever losing one.

The rules this file protects:

* a copy is taken before a file is upgraded, and if the upgrade fails the copy
  goes back, so no center is left half upgraded;
* a file is only touched when the marker inside it says it is that center's;
* a backup carries a manifest, and a manifest whose file changed or belongs to
  another center is refused on the way back in;
* a restore copies the file that is there now aside first, so it can be undone.
"""
import json
import sqlite3
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from control import archive, files, restore, upgrade
from control.models import CenterFile


def make_file(path, slug, tables=("students",)):
    path = Path(path)
    connection = sqlite3.connect(str(path))
    connection.execute("CREATE TABLE center_identity (slug text)")
    connection.execute("INSERT INTO center_identity (slug) VALUES (?)", [slug])
    for table in tables:
        connection.execute(f"CREATE TABLE {table} (id integer primary key, name text)")
    connection.commit()
    connection.close()
    return path


def center_row(slug, path):
    """A CenterFile without the database: these tests never save one."""
    return CenterFile(slug=slug, name=slug, owner_username="owner", path=str(path))


class FileTests(SimpleTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.slug = "noor-abc123"
        self.path = make_file(self.base / f"{self.slug}.sqlite3", self.slug)

    def test_a_copy_is_byte_for_byte(self):
        copy = files.safety_copy(self.path, self.base)
        self.assertTrue(copy.exists())
        self.assertNotEqual(copy, self.path)
        self.assertEqual(files.sha256_of(copy), files.sha256_of(self.path))

    def test_two_copies_in_the_same_second_never_overwrite(self):
        first = files.safety_copy(self.path, self.base)
        second = files.safety_copy(self.path, self.base)
        self.assertNotEqual(first, second)
        self.assertTrue(second.exists())

    def test_a_file_that_is_not_this_center_is_left_alone(self):
        problem = files.identity_problem(self.path, "other-xyz789")
        self.assertIn("other-xyz789", problem)
        self.assertEqual(files.identity_problem(self.path, self.slug), "")

    def test_a_file_with_no_marker_is_refused(self):
        bare = self.base / "bare.sqlite3"
        sqlite3.connect(str(bare)).execute("CREATE TABLE t (id integer)").connection.close()
        self.assertTrue(files.identity_problem(bare, self.slug))

    def test_a_failed_upgrade_puts_the_file_back(self):
        before = files.sha256_of(self.path)

        def explode(center):
            with open(center.path, "ab") as handle:
                handle.write(b"half written")
            raise RuntimeError("الجداول باظت")

        row = upgrade.migrate_one(center_row(self.slug, self.path), base=self.base, run=explode)
        self.assertFalse(row["ok"])
        self.assertIn("الجداول باظت", row["message"])
        self.assertEqual(files.sha256_of(self.path), before)

    def test_a_failed_upgrade_leaves_a_copy_to_look_at(self):
        def explode(center):
            raise RuntimeError("boom")

        row = upgrade.migrate_one(center_row(self.slug, self.path), base=self.base, run=explode)
        self.assertTrue(Path(row["copy"]).exists())

    def test_a_good_upgrade_keeps_the_copy_and_says_so(self):
        row = upgrade.migrate_one(center_row(self.slug, self.path), base=self.base, run=lambda c: None)
        self.assertTrue(row["ok"])
        self.assertTrue(Path(row["copy"]).exists())
        self.assertEqual(files.sha256_of(Path(row["copy"])), files.sha256_of(self.path))

    def test_a_missing_file_is_a_failure_not_a_crash(self):
        row = upgrade.migrate_one(center_row("gone-000000", self.base / "gone.sqlite3"), base=self.base)
        self.assertFalse(row["ok"])
        self.assertIn("مش موجود", row["message"])

    def test_a_file_of_another_center_is_never_upgraded(self):
        row = upgrade.migrate_one(center_row("other-xyz789", self.path), base=self.base, run=lambda c: None)
        self.assertFalse(row["ok"])
        self.assertIn("other-xyz789", row["message"])


class ArchiveTests(SimpleTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name)
        self.slug = "noor-abc123"
        self.path = make_file(self.base / f"{self.slug}.sqlite3", self.slug)
        self.center = center_row(self.slug, self.path)
        self.out = self.base / "backup"

    def backup(self, centers=None):
        return archive.backup_all(centers or [self.center], self.out)

    def test_a_backup_holds_the_file_and_a_manifest(self):
        manifest = self.backup()
        self.assertTrue((self.out / f"{self.slug}.sqlite3").exists())
        self.assertTrue((self.out / archive.MANIFEST_NAME).exists())
        entry = manifest["centers"][0]
        self.assertEqual(entry["slug"], self.slug)
        self.assertEqual(entry["sha256"], files.sha256_of(self.path))
        self.assertEqual(entry["identity"], self.slug)

    def test_the_manifest_on_disk_says_the_same(self):
        self.backup()
        manifest = archive.read_manifest(self.out)
        self.assertEqual(manifest["version"], files.MANIFEST_VERSION)
        self.assertEqual(manifest["centers"][0]["file"], f"{self.slug}.sqlite3")

    def test_a_folder_with_no_manifest_is_not_a_backup(self):
        self.out.mkdir()
        with self.assertRaises(archive.ArchiveError):
            archive.read_manifest(self.out)

    def test_a_backup_stops_when_a_center_is_missing(self):
        with self.assertRaises(archive.ArchiveError):
            self.backup([center_row("gone-000000", self.base / "gone.sqlite3")])

    def test_a_backup_stops_when_a_file_is_another_center(self):
        with self.assertRaises(archive.ArchiveError):
            self.backup([center_row("other-xyz789", self.path)])

    def test_a_changed_file_in_the_backup_is_refused(self):
        manifest = self.backup()
        copy = self.out / f"{self.slug}.sqlite3"
        with open(copy, "ab") as handle:
            handle.write(b"tampered")
        with self.assertRaises(archive.ArchiveError):
            list(archive.verified_entries(self.out, manifest))

    def test_a_swapped_file_is_refused(self):
        manifest = self.backup()
        other = make_file(self.base / "other.sqlite3", "other-xyz789")
        (self.out / f"{self.slug}.sqlite3").write_bytes(other.read_bytes())
        with self.assertRaises(archive.ArchiveError):
            list(archive.verified_entries(self.out, manifest))

    def test_a_restore_puts_the_file_back_and_keeps_what_was_there(self):
        manifest = self.backup()
        with open(self.path, "ab") as handle:
            handle.write(b"junk added after the backup")
        changed = files.sha256_of(self.path)
        results = restore.restore_all(self.out, [self.center], base=self.base)
        self.assertTrue(results[0]["ok"])
        self.assertEqual(files.sha256_of(self.path), manifest["centers"][0]["sha256"])
        self.assertTrue(Path(results[0]["copy"]).exists())
        self.assertEqual(files.sha256_of(Path(results[0]["copy"])), changed)

    def test_a_restore_skips_a_center_that_is_not_registered_here(self):
        self.backup()
        results = restore.restore_all(self.out, [], base=self.base)
        self.assertFalse(results[0]["ok"])
        self.assertIn("مش مسجّل", results[0]["message"])

    def test_a_restore_of_one_center_leaves_the_others_alone(self):
        second = make_file(self.base / "two-def456.sqlite3", "two-def456")
        self.backup([self.center, center_row("two-def456", second)])
        results = restore.restore_all(self.out, [self.center], base=self.base, only=[self.slug])
        self.assertEqual([row["slug"] for row in results], [self.slug])

    def test_a_restore_that_finds_nothing_to_do_says_so(self):
        self.backup()
        with self.assertRaises(archive.ArchiveError):
            restore.restore_all(self.out, [self.center], base=self.base, only=["nope-000000"])
