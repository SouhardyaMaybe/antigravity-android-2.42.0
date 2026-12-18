# Android ARM64 device verification

## Why a native device runner is used

The 2.42.0 backend is ARM64-only. The standard GitHub x86_64 Android emulator cannot boot the ARM64 system image, and the official AOSP ARM64 emulator artifact URLs checked for this project return 404. An x86_64 image would not verify the actual backend, so it is not used as a substitute.

The project therefore uses a real Android **16 / API 36 / arm64-v8a** environment through the self-hosted `android-arm64` runner label. GitHub Actions performs checkout, dependency setup, upstream verification, Java/D8 compilation, APK packaging/signing, installation, and assertions. There is no manual/local build path.

## Runner contract

- Runner name: `android-16-arm64-device-01`.
- Labels: `self-hosted`, `Linux`, `ARM64`, `android-arm64`.
- Start command: `RUNNER_ALLOW_RUNASROOT=1 /root/actions-runner/run.sh`.
- Do not attach an artificial short process timeout; the runner must stay alive for long builds.
- Registration tokens and runner credentials are never committed or printed. Signing keys are generated ephemerally for debug instrumentation only.

Only trusted branch and `workflow_dispatch` workflows should use this runner. **Do not enable untrusted fork pull-request jobs on it.** A self-hosted runner executes repository code with host permissions, so branch protection and review of workflow/script changes are mandatory.

## Workflow

`.github/workflows/device.yml`:

1. Runs the host-safe workflow on GitHub-hosted infrastructure.
2. Downloads and verifies the official 2.42.0 artifact.
3. Generates an ephemeral CI signing key and builds the debug `com.agy.dev` APK in Actions.
4. Installs it with `pm`, grants required storage/notification permissions, and starts the launcher activity.
5. Waits for token-free `bootstrap.status` to report `ready` and `ui_loaded`.
6. Rejects unauthenticated gateway requests (401) and wrong Host headers (403).
7. Confirms authorized status and a harmless authorized `printf m1-ok` command.

`tools/ci_device_tests.sh` uses native Android commands (`pm`, `am`, `appops`, `run-as`, `logcat`) and direct loopback HTTP, so no emulator or ADB port forwarding is required.

## Current limitations

- This verifies startup, dynamic HTTP, bootstrap minting, page-load, and gateway authentication—not the complete feature matrix.
- OAuth, microphone, WebRTC, Accessibility/MediaProjection, passkeys, Shizuku, DeX, and physical multi-window behavior need their own evidence.
- Hosted x86_64 emulator failure and unavailable AOSP artifacts are infrastructure facts, not proof that the app itself works. M1 is marked verified only after the native device assertions pass.
