#!/usr/bin/env bash
# Host-safe test suite for GitHub Actions. Never starts the Android core or APK.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

export TMPDIR="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
export PYTHONPYCACHEPREFIX="${PYTHONPYCACHEPREFIX:-$TMPDIR/agy-pycache}"
mkdir -p "$TMPDIR" "$PYTHONPYCACHEPREFIX"

python3 modules/upstream/tests/test_prepare_upstream.py
bash modules/core/tests/run_all.sh
bash modules/patches/tests/run_all.sh
bash modules/io/tests/run_all.sh
bash modules/env/tests/run_all.sh
bash modules/builder/tests/run_all.sh
bash web/tests/selftest.sh
bash env/tests/selftest

ASSETS="$TMPDIR/agy-env-dist" bash env/build.sh assets
ASSETS="$TMPDIR/agy-env-dist" bash env/tests/invariant
python3 -m py_compile env/overlay/bin/agy-daemon env/overlay/lib/daemon/*.py

printf '\nAll host-safe Antigravity Android tests passed.\n'
