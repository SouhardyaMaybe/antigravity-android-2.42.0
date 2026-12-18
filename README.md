# Antigravity App 2.42.0 for Android

> **Development status:** this repository is an active migration of the previous Android host to **Antigravity App 2.42.0**. It is **not yet a complete or full-parity release**. Track implementation evidence in [`docs/FEATURE_MATRIX.md`](docs/FEATURE_MATRIX.md).

## Goal

Run the official Antigravity App 2.42.0 backend and UI on Android ARM64, with Android-native replacements for Electron/desktop integrations and **all APK builds, signing, tests, and releases performed exclusively through GitHub Actions**.

The project preserves original Google authentication, account eligibility, enterprise policy, and plugin review behavior. **No region or authentication bypass edition is produced.**

## Upstream baseline

- Official artifact: Antigravity App **2.42.0**, build `6194469217894400`.
- Source: official Google Linux ARM64 `Antigravity.tar.gz`.
- Archive SHA-256: `0c1208bbbdaec55b5df080f0964d0ad9175d13e3d70def82fe4858d549d89175`.
- Full component hashes and compatibility findings: [`docs/UPSTREAM.md`](docs/UPSTREAM.md).

The Actions pipeline downloads and verifies the upstream artifact instead of committing it to Git.

## Current implementation tracks

1. **M0 — foundation:** upstream lock/provenance, safe artifact preparation, host-test CI, private-secret signing, and feature tracking.
2. **M1 — authenticated core boot:** dynamic loopback HTTP, environment/stdin secrets, `/auth/mint`, upstream core-served UI, secure gateway, and Android emulator verification.
3. **M2 — core workflows:** conversations, projects, files, review/diff, Git, terminal, settings, and automations.
4. **M3 — advanced parity:** plugins/MCP, built-in browser, voice, remote control/SSH, enterprise controls, and consent-gated Android computer use.
5. **M4 — release:** signed standard APK, checksums, provenance/SBOM, feature evidence, and honest remaining limitations.

See the [feature matrix](docs/FEATURE_MATRIX.md) before installing any development artifact.

## GitHub Actions

### Automatic tests

`.github/workflows/test.yml` runs host-safe tests on branches, pull requests, reusable workflow calls, and manual dispatch. It never starts the proprietary Android core or installs an APK.

### Build and tagged release

`.github/workflows/build.yml` runs on manual dispatch and `v*` tags. It:

1. Runs the required host-test workflow.
2. Downloads and verifies the locked official upstream archive.
3. Selects the verified core archive for the Android runtime.
4. Refuses packaging if version/checksum declarations still identify a legacy runtime.
5. Builds and signs the standard APK with a private release identity.
6. Publishes the APK, SHA-256 checksums, and upstream provenance through Actions.

### Android device verification

`.github/workflows/device.yml` builds and verifies the debug APK on a real Android 16 ARM64 device through the self-hosted `android-arm64` runner. It uses trusted branch/manual workflows only; untrusted fork PRs are not allowed on that runner. See [`docs/ANDROID_TESTING.md`](docs/ANDROID_TESTING.md).

### Required signing secrets

Configure these repository Actions secrets before running a release build:

| Secret | Purpose |
|---|---|
| `AGY_RELEASE_KEYSTORE_BASE64` | Base64-encoded private release keystore |
| `AGY_RELEASE_KEY_ALIAS` | Private key alias |
| `AGY_RELEASE_KEY_PASS` | Private key password |
| `AGY_RELEASE_STORE_PASS` | Keystore password |

The old embedded debug keystore has been removed and is never a release fallback. Do not put signing credentials in source, issues, pull requests, or chat.

## Repository map

```text
app/                    Android Java host and WebView lifecycle
config/                 App versions and locked upstream provenance
modules/upstream/       Hash-verifying upstream preparation and release guard
modules/core/           Runtime extraction, validation, and manifests
modules/patches/        Compatibility-only binary patch engines
modules/runner/         Runtime preparation and process lifecycle
modules/io/             Event bus and stream interception
modules/env/            Environment, diagnostics, and gateway client
modules/builder/        Gradle-free APK build pipeline
env/                    Bionic userspace, package manager, and daemon
web/                    Legacy host integration assets (M1 revalidation required)
docs/                   Upstream provenance and parity tracker
.github/workflows/      Actions-only test/build/release automation
```

## Security requirements

- Authenticate every local system-gateway request; loopback alone is not an authorization boundary.
- Do not expose admin CSRF or host tokens through process arguments or logs.
- Use the 2.42.0 single-use `/auth/mint` UI bootstrap flow.
- Preserve upstream authentication, enterprise, plugin-review, and browser-safety policies.
- Never sign releases with a repository-contained or otherwise public private key.
- Do not mark features complete without Android execution evidence.

## Origin

The initial Android host was imported from [`werdio325-png/antigravity-android`](https://github.com/werdio325-png/antigravity-android). The target upstream is the official Antigravity App 2.42.0 Linux ARM64 release. See [`LICENSE`](LICENSE) and [`docs/UPSTREAM.md`](docs/UPSTREAM.md) for licensing/provenance notes.
