#!/usr/bin/env bash
# Runs only inside the GitHub Actions Android emulator job.
set -euo pipefail

PKG="com.agy.dev"
APK="dist/antigravity-emulator.apk"
STATUS="/data/user/0/$PKG/files/logs/bootstrap.status"
CORE_LOG="/data/user/0/$PKG/files/logs/core.log"
WORK="${RUNNER_TEMP:-/tmp}/agy-emulator"
mkdir -p "$WORK"

fail() {
    echo "[emulator] ERROR: $*" >&2
    return 1
}

dump_diagnostics() {
    echo "[emulator] bootstrap.status:"
    adb shell "run-as $PKG cat $STATUS" 2>/dev/null || true
    echo "[emulator] core.log tail:"
    adb shell "run-as $PKG tail -n 120 $CORE_LOG" 2>/dev/null || true
    echo "[emulator] relevant logcat tail:"
    adb logcat -d -t 250 | grep -E 'CoreServer|CoreProcess|CorePort|CoreBootstrap|WebViewHost|AndroidRuntime|SystemGateway' | tail -n 100 || true
}

wait_phase() {
    local wanted="$1" attempts="$2" status=""
    for ((i = 0; i < attempts; i++)); do
        status="$(adb shell "run-as $PKG cat $STATUS" 2>/dev/null || true)"
        if printf '%s' "$status" | grep -Fq "\"phase\":\"$wanted\""; then
            printf '[emulator] reached %s\n' "$wanted"
            return 0
        fi
        sleep 2
    done
    echo "[emulator] timed out waiting for $wanted; last status: $status" >&2
    dump_diagnostics
    return 1
}

cleanup() {
    if [ -n "${GATEWAY_PORT:-}" ]; then
        adb forward --remove "tcp:$GATEWAY_PORT" 2>/dev/null || true
    fi
}
trap cleanup EXIT

[ -f "$APK" ] || fail "missing $APK"
adb wait-for-device
adb shell input keyevent 82 >/dev/null 2>&1 || true
adb install -r -t "$APK"
adb shell pm grant "$PKG" android.permission.READ_EXTERNAL_STORAGE >/dev/null 2>&1 || true
adb shell pm grant "$PKG" android.permission.WRITE_EXTERNAL_STORAGE >/dev/null 2>&1 || true
adb shell pm grant "$PKG" android.permission.POST_NOTIFICATIONS >/dev/null 2>&1 || true
adb shell pm grant "$PKG" android.permission.CAMERA >/dev/null 2>&1 || true
adb shell appops set "$PKG" MANAGE_EXTERNAL_STORAGE allow
adb shell am force-stop "$PKG"
adb shell am start -W -n "$PKG/com.agy.ui.launcher.LauncherDarkActivity"

wait_phase ready 120
if adb shell "run-as $PKG grep -E 'FATAL ERROR|core start failed|runtime integrity check failed' $CORE_LOG" 2>/dev/null; then
    dump_diagnostics
    fail "core log contains a fatal startup error"
fi
wait_phase ui_loaded 60

GATEWAY_PORT="$(adb shell "run-as $PKG cat /data/user/0/$PKG/files/logs/gateway.port" | tr -d '\r\n')"
GATEWAY_TOKEN="$(adb shell "run-as $PKG cat /data/user/0/$PKG/files/logs/gateway.token" | tr -d '\r\n')"
[ -n "$GATEWAY_PORT" ] || fail "gateway port is empty"
[ -n "$GATEWAY_TOKEN" ] || fail "gateway token is empty"
adb forward "tcp:$GATEWAY_PORT" "tcp:$GATEWAY_PORT"
BASE="http://127.0.0.1:$GATEWAY_PORT/gateway"

unauth_code="$(curl -sS -o "$WORK/unauth.json" -w '%{http_code}' "$BASE/status")"
[ "$unauth_code" = "401" ] || {
    cat "$WORK/unauth.json" >&2
    fail "unauthenticated gateway status returned $unauth_code instead of 401"
}

bad_host_code="$(curl -sS -o "$WORK/bad-host.json" -w '%{http_code}' \
    -H 'Host: attacker.invalid' -H "Authorization: Bearer $GATEWAY_TOKEN" "$BASE/status")"
[ "$bad_host_code" = "403" ] || {
    cat "$WORK/bad-host.json" >&2
    fail "bad Host gateway status returned $bad_host_code instead of 403"
}

status_code="$(curl -sS -o "$WORK/status.json" -w '%{http_code}' \
    -H "Authorization: Bearer $GATEWAY_TOKEN" "$BASE/status")"
[ "$status_code" = "200" ] || {
    cat "$WORK/status.json" >&2
    fail "authorized gateway status returned $status_code instead of 200"
}
grep -Fq '"status":"online"' "$WORK/status.json" || fail "gateway status is not online"

exec_code="$(curl -sS -o "$WORK/exec.json" -w '%{http_code}' \
    -H "Authorization: Bearer $GATEWAY_TOKEN" -H 'Content-Type: application/json' \
    --data '{"command":"exec","payload":{"cmd":"printf m1-ok","timeout_ms":5000}}' "$BASE")"
[ "$exec_code" = "200" ] || {
    cat "$WORK/exec.json" >&2
    fail "authorized exec returned $exec_code instead of 200"
}
grep -Fq 'm1-ok' "$WORK/exec.json" || {
    cat "$WORK/exec.json" >&2
    fail "authorized exec did not return expected stdout"
}

printf '[emulator] PASS: 2.42.0 core bootstrap, UI load, gateway auth, Host validation, and authorized exec\n'
