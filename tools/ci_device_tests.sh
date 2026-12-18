#!/usr/bin/env bash
# Real Android ARM64 checks through an authorized ADB shell on the self-hosted runner.
set -euo pipefail

PKG="com.agy.dev"
APK="dist/antigravity-emulator.apk"
SERIAL="${AGY_ADB_SERIAL:-}"
STATUS="/data/user/0/$PKG/files/logs/bootstrap.status"
CORE_LOG="/data/user/0/$PKG/files/logs/core.log"
WORK="${RUNNER_TEMP:-/tmp}/agy-device"
mkdir -p "$WORK"

fail() {
    echo "[device] ERROR: $*" >&2
    return 1
}

device() {
    adb -s "$SERIAL" shell "$@"
}

dump_loader_diagnostics() {
    local bin="/data/user/0/$PKG/files/runtime/bin"
    local lib="/data/user/0/$PKG/files/runtime/lib"
    local log="$WORK/loader-debug.log"
    local diag_csrf
    diag_csrf="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
    echo "[device] bounded glibc loader diagnostic (20s, sidecars disabled):"
    device run-as "$PKG" env \
        HOME="/data/user/0/$PKG/files" \
        TMPDIR="/data/user/0/$PKG/cache" \
        ANTIGRAVITY_SERVER_CSRF_TOKEN="$diag_csrf" \
        AGY_REQUIRE_AUTHENTICATED_UI_BOOTSTRAP=1 \
        LD_DEBUG=files,libs \
        /system/bin/timeout 20 \
        "$bin/libloader.so" --library-path "$lib" \
        --preload "$lib/liblse_compat.so" \
        "$bin/liblanguage_server.so" \
        --standalone \
        --override_ide_name antigravity \
        --subclient_type hub \
        --override_ide_version 2.42.0 \
        --override_user_agent_name antigravity \
        --https_server_port 0 \
        --http_server_port 0 \
        --app_data_dir antigravity-app-ci-diagnostic \
        >"$log" 2>&1 || true
    tail -n 180 "$log" 2>/dev/null || true
}

dump_diagnostics() {
    echo "[device] bootstrap.status:"
    device run-as "$PKG" cat "$STATUS" 2>&1 || true
    echo "[device] core.log tail:"
    device run-as "$PKG" tail -n 120 "$CORE_LOG" 2>&1 || true
    if device "run-as $PKG grep -q 'core process exited before it became ready' $CORE_LOG" 2>/dev/null; then
        dump_loader_diagnostics
    fi
    echo "[device] relevant logcat tail:"
    adb -s "$SERIAL" logcat -d -t 250 | grep -E 'CoreServer|CoreProcess|CorePort|CoreBootstrap|WebViewHost|AndroidRuntime|SystemGateway' | tail -n 100 || true
}

wait_phase() {
    local wanted="$1" attempts="$2" status=""
    for ((i = 0; i < attempts; i++)); do
        if ! device pm path "$PKG" >/dev/null 2>&1; then
            echo "[device] $PKG is not installed or ADB is unavailable" >&2
            dump_diagnostics
            return 1
        fi
        status="$(device run-as "$PKG" cat "$STATUS" 2>/dev/null || true)"
        if printf '%s' "$status" | grep -Fq "\"phase\":\"$wanted\""; then
            printf '[device] reached %s\n' "$wanted"
            return 0
        fi
        if printf '%s' "$status" | grep -Fq '"phase":"failed"'; then
            echo "[device] bootstrap entered failed phase while waiting for $wanted: $status" >&2
            dump_diagnostics
            return 1
        fi
        sleep 2
    done
    echo "[device] timed out waiting for $wanted; last status: $status" >&2
    dump_diagnostics
    return 1
}

[ -n "$SERIAL" ] || fail "AGY_ADB_SERIAL is not configured"
[ -f "$APK" ] || fail "missing $APK"
adb connect "$SERIAL"
# This runner uses an already-booted physical phone. Do not wait indefinitely
# for a stale endpoint after its Wireless debugging address/port changes.
[ "$(adb -s "$SERIAL" get-state)" = "device" ] || fail "ADB device is not online"
device input keyevent 82 >/dev/null 2>&1 || true

# CI uses a new ephemeral signing key each run. Remove only the disposable debug
# package so a previous run's certificate cannot block this clean installation.
adb -s "$SERIAL" uninstall "$PKG" >/dev/null 2>&1 || true
adb -s "$SERIAL" install -t "$APK"
device pm grant "$PKG" android.permission.READ_EXTERNAL_STORAGE >/dev/null 2>&1 || true
device pm grant "$PKG" android.permission.WRITE_EXTERNAL_STORAGE >/dev/null 2>&1 || true
device pm grant "$PKG" android.permission.POST_NOTIFICATIONS >/dev/null 2>&1 || true
device pm grant "$PKG" android.permission.CAMERA >/dev/null 2>&1 || true
device appops set "$PKG" MANAGE_EXTERNAL_STORAGE allow
device am force-stop "$PKG"
device am start -W -n "$PKG/com.agy.ui.launcher.LauncherDarkActivity"

wait_phase ready 120
if device "run-as $PKG grep -E 'FATAL ERROR|core start failed|runtime integrity check failed' $CORE_LOG" 2>/dev/null; then
    dump_diagnostics
    fail "core log contains a fatal startup error"
fi
wait_phase ui_loaded 60

GATEWAY_PORT="$(device run-as "$PKG" cat "/data/user/0/$PKG/files/logs/gateway.port" | tr -d '\r\n')"
GATEWAY_TOKEN="$(device run-as "$PKG" cat "/data/user/0/$PKG/files/logs/gateway.token" | tr -d '\r\n')"
[ -n "$GATEWAY_PORT" ] || fail "gateway port is empty"
[ -n "$GATEWAY_TOKEN" ] || fail "gateway token is empty"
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

printf '[device] PASS: 2.42.0 core bootstrap, UI load, gateway auth, Host validation, and authorized exec\n'
