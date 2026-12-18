# Development release notes

## Unreleased — Antigravity App 2.42.0 Android migration

This repository has not yet produced a full-parity 2.42.0 Android release.

### M0: reproducible and secure foundation (in progress)

- Added official upstream version/build/component locks and independently computed SHA-256 provenance.
- Added bounded, hash-verifying upstream preparation with selective extraction and output-path checks.
- Added synthetic archive tests that do not download or execute the proprietary core.
- Replaced the legacy dual-edition CI with host tests and a standard secure build workflow.
- Removed the embedded development keystore and region-bypass build entry points.
- Release signing now requires private `AGY_RELEASE_*` credentials supplied by GitHub Actions secrets.
- Added a version/readiness guard that blocks packaging while legacy 2.11.0 declarations remain.
- Added `docs/UPSTREAM.md` and the authoritative `docs/FEATURE_MATRIX.md`.

### Required before a 2.42.0 release

- Integrate and boot the actual 2.42.0 core using dynamic HTTP and `/auth/mint` authentication.
- Replace the legacy gateway's unauthenticated command execution with authenticated IPC.
- Verify the complete feature matrix through GitHub Actions and Android device/emulator evidence.

Older `v2.4.x` release notes referred to the imported baseline and are intentionally not presented as releases of this repository.
