#!/usr/bin/env bash
# 08_sign.sh - Sign an aligned APK with a private release identity.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TOOLS_DIR="${TOOLS_DIR:-$(cd "$SCRIPT_DIR/../../tools" && pwd)}"

ALIGNED_APK="${1:?aligned APK path is required}"
OUT_APK="${2:?output APK path is required}"
KEYSTORE="${AGY_RELEASE_KEYSTORE:-}"
KEY_ALIAS="${AGY_RELEASE_KEY_ALIAS:-}"
KEY_PASS="${AGY_RELEASE_KEY_PASS:-}"
STORE_PASS="${AGY_RELEASE_STORE_PASS:-}"

for name in AGY_RELEASE_KEYSTORE AGY_RELEASE_KEY_ALIAS AGY_RELEASE_KEY_PASS AGY_RELEASE_STORE_PASS; do
    if [ -z "${!name}" ]; then
        echo "[ERROR] $name is required for release signing" >&2
        exit 1
    fi
done
if [ ! -f "$KEYSTORE" ]; then
    echo "[ERROR] Release keystore does not exist: $KEYSTORE" >&2
    exit 1
fi
if [ "$KEYSTORE" = "$TOOLS_DIR/debug.keystore" ]; then
    echo "[ERROR] The public development keystore must not be used for releases" >&2
    exit 1
fi

echo "[*] [08_sign] Signing APK with the private release identity..."
mkdir -p "$(dirname "$OUT_APK")"
apksigner sign \
    --ks "$KEYSTORE" \
    --ks-key-alias "$KEY_ALIAS" \
    --ks-pass "pass:$STORE_PASS" \
    --key-pass "pass:$KEY_PASS" \
    --out "$OUT_APK" \
    "$ALIGNED_APK"

echo "[OK] [08_sign] Signed APK created: $OUT_APK ($(stat -c%s "$OUT_APK") bytes)"
