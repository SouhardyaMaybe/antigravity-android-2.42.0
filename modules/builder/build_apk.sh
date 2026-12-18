#!/usr/bin/env bash
# build_apk.sh - Build and privately sign the standard Antigravity Android APK.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
export BUILD_DIR="$PROJECT_ROOT/build"
export DIST_DIR="$PROJECT_ROOT/dist"
export APP_DIR="$PROJECT_ROOT/app"
export TOOLS_DIR="$PROJECT_ROOT/tools"

if [ -d "/data/user/0/com.agy.dev/files" ] && [ -w "/data/user/0/com.agy.dev/files" ]; then
    export HOME="/data/user/0/com.agy.dev/files"
    export PATH="/data/user/0/com.agy.dev/files/usr/bin:$PATH"
elif [ -d "/data/user/0/com.agy/files" ] && [ -w "/data/user/0/com.agy/files" ]; then
    export HOME="/data/user/0/com.agy/files"
    export PATH="/data/user/0/com.agy/files/usr/bin:$PATH"
fi
export LANG=C.UTF-8
export LC_ALL=C.UTF-8

# The standard edition never applies CLI, enterprise, or region gate bypasses.
export DEV_MODE=0
export NO_BYPASS=1
export SKIP_GATES=1
CUSTOM_PREFIX=""
CUSTOM_OUT=""
EMULATOR_MODE=0

while [ $# -gt 0 ]; do
    case "$1" in
        --emulator)
            # Instrumentation-only package: com.agy.dev, debuggable, same standard core.
            export DEV_MODE=1
            EMULATOR_MODE=1
            shift
            ;;
        --prefix)
            [ $# -ge 2 ] || { echo "[ERROR] --prefix requires a value" >&2; exit 2; }
            CUSTOM_PREFIX="$2"
            shift 2
            ;;
        --out|-o)
            [ $# -ge 2 ] || { echo "[ERROR] --out requires a value" >&2; exit 2; }
            CUSTOM_OUT="$2"
            shift 2
            ;;
        *)
            echo "[ERROR] Unsupported argument: $1" >&2
            echo "Usage: bash build.sh [--prefix NAME] [--out PATH]" >&2
            exit 2
            ;;
    esac
done

BASE_PREFIX="${CUSTOM_PREFIX:-antigravity}"
if [ "$EMULATOR_MODE" = "1" ]; then
    OUT_APK="${CUSTOM_OUT:-$DIST_DIR/${BASE_PREFIX}-emulator.apk}"
else
    OUT_APK="${CUSTOM_OUT:-$DIST_DIR/${BASE_PREFIX}.apk}"
fi

echo "============================================================"
echo "  ANTIGRAVITY ANDROID — STANDARD SECURE BUILD"
echo "  Output: $OUT_APK"
echo "  Mode: $([ "$EMULATOR_MODE" = "1" ] && echo "emulator instrumentation (com.agy.dev)" || echo "standard release (com.agy)")"
echo "  Original Google account and enterprise checks preserved"
echo "============================================================"

for tool in python3 aapt javac java apksigner; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "[ERROR] Missing required build tool: $tool" >&2
        exit 1
    fi
done

# Reject accidental legacy packaging before spending time on compilation.
python3 "$PROJECT_ROOT/modules/upstream/assert_version_ready.py"

echo "[*] Cleaning generated build directories..."
rm -rf "$BUILD_DIR/gen" "$BUILD_DIR/res" "$BUILD_DIR/obj" "$BUILD_DIR/dex" "$BUILD_DIR/staging" \
       "$BUILD_DIR/unaligned.apk" "$BUILD_DIR/aligned.apk"
mkdir -p "$BUILD_DIR/gen" "$BUILD_DIR/res" "$BUILD_DIR/obj" "$BUILD_DIR/dex" "$BUILD_DIR/staging" "$DIST_DIR"

echo -e "\n>>> [1/8] Generating Configs..."
python3 "$SCRIPT_DIR/01_gen_config.py" "$BUILD_DIR"
TARGET_MANIFEST="$BUILD_DIR/AndroidManifest.xml"

echo -e "\n>>> [2/8] Generating R.java..."
bash "$SCRIPT_DIR/02_r_java.sh" "$BUILD_DIR/gen" "$TARGET_MANIFEST" "$APP_DIR/src/main/res" "$TOOLS_DIR/android.jar" "$BUILD_DIR/res"

echo -e "\n>>> [3/8] Compiling Java Sources..."
bash "$SCRIPT_DIR/03_compile_java.sh" "$BUILD_DIR/obj" "$BUILD_DIR/gen" "$APP_DIR/src/main/java" "$TOOLS_DIR/android.jar"

echo -e "\n>>> [4/8] Converting Bytecode to classes.dex (D8)..."
bash "$SCRIPT_DIR/04_dex.sh" "$BUILD_DIR/dex" "$BUILD_DIR/obj" "$TOOLS_DIR/r8.jar" "$TOOLS_DIR/android.jar" 24

echo -e "\n>>> [5/8] Staging Runtime and Web Assets..."
python3 "$SCRIPT_DIR/05_stage_assets.py" "$BUILD_DIR/staging" --no-bypass

echo -e "\n>>> [6/8] Packaging Unaligned APK..."
bash "$SCRIPT_DIR/06_package.sh" "$BUILD_DIR/unaligned.apk" "$TARGET_MANIFEST" "$APP_DIR/src/main/res" "$TOOLS_DIR/android.jar" "$BUILD_DIR/staging/assets" "$BUILD_DIR/dex/classes.dex" "$BUILD_DIR/res"

echo -e "\n>>> [7/8] ZipAligning APK..."
python3 "$SCRIPT_DIR/align.py" "$BUILD_DIR/unaligned.apk" "$BUILD_DIR/aligned.apk" 4

echo -e "\n>>> [8/8] Signing and Verifying APK..."
bash "$SCRIPT_DIR/08_sign.sh" "$BUILD_DIR/aligned.apk" "$OUT_APK"
bash "$SCRIPT_DIR/09_verify.sh" "$OUT_APK"

echo "============================================================"
echo "  BUILD SUCCESSFUL: $OUT_APK ($(stat -c%s "$OUT_APK") bytes)"
echo "============================================================"
