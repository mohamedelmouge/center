#!/usr/bin/env bash
# Tests for the phone's offline layer: the same assets/offline.js the app runs.
#   ./run_offline_tests.sh
set -euo pipefail
cd "$(dirname "$0")/.."
command -v node >/dev/null || { echo "node is needed for these tests" >&2; exit 1; }
node test/offline_test.js
node test/screens_test.js
node test/print_test.js
