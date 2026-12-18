# Upstream provenance: Antigravity App 2.42.0

## Official source

- Product: **Antigravity App 2.42.0** (not Antigravity IDE).
- Release date: December 17, 2026.
- Build ID: `6194469217894400`.
- Electron version: `44.9.1`.
- Release notes: <https://antigravity.google/docs/changelog.md?tab=hub&version=2.42.0>
- Official Linux ARM64 archive: <https://storage.googleapis.com/antigravity-public/antigravity-hub/2.42.0-6194469217894400/linux-arm/Antigravity.tar.gz>

## Verified hashes

| Artifact | Size | SHA-256 |
|---|---:|---|
| `Antigravity.tar.gz` | 226,212,103 bytes | `0c1208bbbdaec55b5df080f0964d0ad9175d13e3d70def82fe4858d549d89175` |
| `resources/bin/language_server` | 263,934,952 bytes | `163a4ac3feaa13251d9a8a27017bea12ce3ce89e8896eb16efc57b20e99a4d26` |
| `resources/app.asar` | 8,260,069 bytes | `bbf8e02cfd449ce29ea0f3276dfc536150321ea5c385bf1d95a436a464961d05` |

The lock file is `config/upstream-2.42.0.json`. The Actions pipeline downloads the archive and verifies it before extraction; the 226 MB upstream package is not committed to this repository.

## Compatibility findings that affect the port

- The 2.42.0 host uses dynamic **HTTP** on `127.0.0.1`, not the older fixed HTTPS setup.
- Admin CSRF is passed through `ANTIGRAVITY_SERVER_CSRF_TOKEN`; UI bootstrap is mandatory.
- Each UI navigation obtains a single-use token from `POST /auth/mint` and appends it as `#t=...`.
- The upstream host bridge uses loopback, exact Host, random Bearer token, and constant-time comparison.
- The core serves the current UI. The older v2.11.0 frontend is not a valid substitute.
- `app.asar.unpacked/node_modules/chrome-devtools-mcp` is required for the Chrome DevTools MCP integration.
- Computer-use helpers are platform-specific and disabled in the upstream Linux build. Android requires a new consent-gated backend rather than a feature-flag bypass.

## Reuse and licensing

The upstream package contains its own Electron/Chromium and dependency notices. The Android build retains relevant upstream artifacts and provenance rather than claiming the core was rebuilt from source. Redistribution and upstream terms must be reviewed alongside `LICENSE`; no account, region, enterprise, or eligibility bypass is produced.
