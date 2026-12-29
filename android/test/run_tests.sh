#!/usr/bin/env bash
# Tests for the student app's own files: the offline layer and the screen split.
#   ./run_tests.sh
set -euo pipefail
cd "$(dirname "$0")/.."
command -v node >/dev/null || { echo "node is needed for these tests" >&2; exit 1; }
node test/screens_test.js
node test/exam_test.js
node test/centers_test.js
node test/teacher_test.js
node test/server_test.js
