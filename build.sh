#!/usr/bin/env bash
# Build the standard secure Antigravity Android APK.
# Usage:
#   bash build.sh
#   bash build.sh --prefix antigravity --out dist/antigravity.apk
#
# Release signing credentials are read from AGY_RELEASE_* environment variables.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec bash "$SCRIPT_DIR/modules/builder/build_apk.sh" "$@"
