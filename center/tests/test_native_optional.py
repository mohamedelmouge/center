"""The app starts and prints on a machine that refuses compiled extensions.

His Windows laptop blocks the DLLs inside h3, python-bidi and Pillow (Application
Control). pip installs them fine; the import is what fails. These tests take
those packages away the same way and check three things:

* the app's startup path does not import a compiled package without a guard;
* `manage.py check` passes with them blocked, so no command can crash on start;
* a PDF still comes out of the pure-Python path, with the Arabic in the right
  order and the numbers not turned around.
"""
import ast
import pathlib
import subprocess
import sys
import tempfile
import unittest

from django.conf import settings
from django.test import SimpleTestCase

REPO = pathlib.Path(settings.BASE_DIR)
COMPILED = {
    "h3", "bidi", "PIL", "numpy", "cv2", "charset_normalizer", "_rl_accel",
    "cryptography", "lxml", "psycopg2", "mysqlclient", "pandas", "scipy",
}
STARTUP = ("apps.py", "models", "urls.py", "views.py", "admin.py", "checks.py")

BLOCKER = '''
import sys
BLOCKED = %r
class Block:
    def find_spec(self, name, path=None, target=None):
        root = name.split(".")[0]
        if root in BLOCKED:
            raise ImportError(
                "DLL load failed while importing " + root +
                ": An Application Control policy has blocked this file."
            )
        return None
sys.meta_path.insert(0, Block())
'''


def run_blocked(code, timeout=60, blocked=None):
    """Run a snippet in a fresh interpreter with compiled packages blocked."""
    script = BLOCKER % sorted(blocked or COMPILED) + code
    env = {
        "PYTHONPATH": str(REPO),
        "DJANGO_SETTINGS_MODULE": "smart_center_app.settings.test",
        "PATH": "/usr/bin:/bin",
        "HOME": tempfile.gettempdir(),
    }
    return subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(REPO), env=env, capture_output=True, text=True, timeout=timeout,
    )


def _unguarded(tree, name):
    found = []

    def walk(node, guarded):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.Try):
                walk(child, True)
                continue
            if isinstance(child, (ast.Import, ast.ImportFrom)):
                roots = (
                    [alias.name.split(".")[0] for alias in child.names]
                    if isinstance(child, ast.Import)
                    else [(child.module or "").split(".")[0]]
                )
                for root in roots:
                    if root in COMPILED and not guarded:
                        found.append("%s:%d imports %s" % (name, child.lineno, root))
                continue
            walk(child, guarded)

    walk(tree, False)
    return found


def _unguarded_imports(path):
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except SyntaxError:  # pragma: no cover - a broken file fails elsewhere
        return []
    return _unguarded(tree, str(path.relative_to(REPO)))


class BlockedImportScanTests(SimpleTestCase):
    """A hard import of a compiled package at module level is how he got stuck."""

    def test_no_startup_module_imports_a_compiled_package_unguarded(self):
        offenders = []
        for path in REPO.rglob("*.py"):
            parts = set(path.parts)
            if "tests" in parts or "migrations" in parts or "test" in parts:
                continue
            if path.name not in STARTUP and path.parent.name not in STARTUP:
                continue
            offenders.extend(_unguarded_imports(path))
        self.assertEqual(offenders, [], "\n".join(offenders))

    def test_the_scan_would_catch_a_real_one(self):
        self.assertEqual(_unguarded(ast.parse("import PIL\n"), "sample.py"),
                         ["sample.py:1 imports PIL"])

    def test_a_guarded_import_is_not_an_offender(self):
        source = "try:\n    import PIL\nexcept Exception:\n    PIL = None\n"
        self.assertEqual(_unguarded(ast.parse(source), "sample.py"), [])


class StartupWithNothingCompiledTests(SimpleTestCase):
    def test_check_passes_with_every_compiled_package_blocked(self):
        result = run_blocked(
            "import django\ndjango.setup()\n"
            "from django.core.management import call_command\n"
            "call_command('check')\n"
            "print('CHECK-OK')\n"
        )
        self.assertIn("CHECK-OK", result.stdout, result.stderr)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_the_search_reports_the_grid_path(self):
        result = run_blocked(
            "import django\ndjango.setup()\n"
            "from control import search\n"
            "print('BACKEND', search.BACKEND)\n"
        )
        self.assertIn("BACKEND grid", result.stdout, result.stderr)

    def test_the_pdf_reports_our_own_reordering(self):
        result = run_blocked(
            "import django\ndjango.setup()\n"
            "from printing import pdf\n"
            "print('BIDI', pdf.BIDI_BACKEND)\n"
        )
        self.assertIn("BIDI own", result.stdout, result.stderr)


class PdfWithoutNativeTests(SimpleTestCase):
    def test_a_pdf_is_drawn_with_our_own_reordering(self):
        """reportlab is there, python-bidi is not: the page is drawn by our code."""
        with tempfile.TemporaryDirectory() as folder:
            target = pathlib.Path(folder) / "plain.pdf"
            result = run_blocked(
                "import django\ndjango.setup()\n"
                "from reportlab.pdfgen import canvas\n"
                "from printing import pdf\n"
                "print('BIDI', pdf.BIDI_BACKEND)\n"
                "c = canvas.Canvas(%r, pagesize=(300, 200))\n" % str(target) +
                "c.setFont('Helvetica', 12)\n"
                "c.drawString(10, 180, pdf.shaped('سنتر النور'))\n"
                "c.drawString(10, 160, pdf.shaped('الاشتراك 400 جنيه'))\n"
                "c.drawString(10, 140, pdf.shaped('تاريخ 2026-12-29'))\n"
                "c.drawString(10, 120, 'Hello 1001')\n"
                "c.save()\n"
                "print('PDF-OK')\n",
                blocked={"bidi"},
            )
            self.assertIn("BIDI own", result.stdout, result.stderr)
            self.assertIn("PDF-OK", result.stdout, result.stderr)
            data = target.read_bytes()
            self.assertTrue(data.startswith(b"%PDF"), data[:20])
            self.assertIn(b"/Type /Page", data)
            self.assertGreater(len(data), 500)


class PrintWithoutPillowTests(SimpleTestCase):
    """With the whole compiled set blocked, a print says so instead of crashing."""

    def test_building_a_document_raises_a_readable_message(self):
        result = run_blocked(
            "import django\ndjango.setup()\n"
            "from printing import pdf\n"
            "print('BACKEND', pdf.PDF_BACKEND)\n"
            "try:\n"
            "    pdf.document('عنوان', ['سطر'])\n"
            "except pdf.PdfUnavailable as problem:\n"
            "    print('SAID', str(problem)[:40])\n"
        )
        self.assertIn("BACKEND unavailable", result.stdout, result.stderr)
        self.assertIn("SAID الطبع مش متاح", result.stdout, result.stderr)


class OwnReorderingTests(SimpleTestCase):
    """Our pure-Python reordering, checked against the library where it is here."""

    def setUp(self):
        from printing import bidi

        self.bidi = bidi

    def test_a_plain_arabic_line_is_turned_around(self):
        self.assertEqual(self.bidi.get_display("سنتر النور"), "سنتر النور"[::-1])

    def test_a_number_keeps_its_own_order(self):
        shown = self.bidi.get_display("رقم 1001")
        self.assertTrue(shown.startswith("1001"), shown)

    def test_a_code_with_a_hash_stays_readable(self):
        self.assertIn("1001#G1", self.bidi.get_display("كود 1001#G1"))

    def test_a_date_is_never_turned_around(self):
        self.assertIn("2026-12-29", self.bidi.get_display("تاريخ 2026-12-29"))

    def test_brackets_are_mirrored(self):
        shown = self.bidi.get_display("(المعادي)")
        self.assertEqual(shown.count("("), 1)
        self.assertEqual(shown.count(")"), 1)
        self.assertTrue(shown.startswith("("), shown)

    def test_an_english_line_is_left_alone(self):
        self.assertEqual(self.bidi.get_display("Hello world 1001"), "Hello world 1001")

    def test_an_empty_line_is_empty(self):
        self.assertEqual(self.bidi.get_display(""), "")

    @unittest.skipUnless(
        __import__("importlib").util.find_spec("bidi") is not None,
        "python-bidi is not installed on this machine",
    )
    def test_it_agrees_with_the_library_on_ordinary_lines(self):
        from bidi.algorithm import get_display as native

        samples = [
            "سنتر النور", "رقم 1001", "الاشتراك 400 جنيه", "المعادي (القاهرة)",
            "سنتر النور - المعادي", "الطالب: علي محمد", "1.5 كم", "Hello world",
            "سنتر النور Center", "12,500 جنيه", "مادة رياضيات ٣",
        ]
        for text in samples:
            self.assertEqual(self.bidi.get_display(text), native(text), text)
