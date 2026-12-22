"""The same block of code must not live in two places.

Runs tools/duplication_check.py over the repo and fails when the duplicated
share of the code climbs past the limit. It is a coarse net on purpose: it
catches a copied function or a second copy of a screen, not a repeated line.
"""
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.test import SimpleTestCase

LIMIT = 2.5
ROOT = Path(settings.BASE_DIR)


class DuplicationTests(SimpleTestCase):
    def test_the_repo_has_no_copied_blocks(self):
        script = ROOT / "tools" / "duplication_check.py"
        self.assertTrue(script.exists(), "the duplication check is missing")
        result = subprocess.run(
            [sys.executable, str(script), "--root", str(ROOT), "--max-share", str(LIMIT)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
