# Antigravity App 2.42.0 — Android feature parity tracker

This is the authoritative implementation status for this repository. The goal is full Antigravity **App 2.42.0** coverage, not merely an APK that opens an older UI.

## Status meanings

- **VERIFIED:** implemented and supported by the cited GitHub Actions/device evidence.
- **IN PROGRESS:** actively being implemented; not yet a supported feature.
- **NOT STARTED:** no working Android implementation is claimed.
- **ADAPTED:** works through an Android-native equivalent rather than the Electron/PC implementation.
- **LIMITATION:** Android prevents the exact PC behavior; a safe alternative and remaining gap are documented.

No feature becomes VERIFIED solely because upstream code or strings are present.

| Feature area | Status | Implementation/evidence plan |
|---|---|---|
| Reproducible upstream lock and provenance | VERIFIED | `config/upstream-2.42.0.json`, hash-verifying `modules/upstream/prepare_upstream.py`, synthetic archive tests; official artifact produced 380 hashed files in Actions. |
| GitHub Actions-only build and private signing | IN PROGRESS | `.github/workflows/test.yml` and `build.yml`; private keystore secrets required; legacy version guard blocks premature release. |
| Core agent, conversations, projects, models, plans/quota | IN PROGRESS | M1: upstream 2.42.0 core with dynamic HTTP and authenticated `/auth/mint` bootstrap; host suite is green, Android emulator launch evidence pending. |
| Files, workspaces, review/diff, Git, terminal | NOT STARTED | M2: SAF project paths, Bionic PTY, create/edit/diff/review, Git stage/commit and interactive/split terminal tests. |
| Settings, themes, sectioned settings, touch/image zoom | NOT STARTED | Serve the upstream 2.42.0 UI with additive mobile adaptations only; verify every new settings section and touch/DeX layouts. |
| Automations, sidecars, subagents, swarm | NOT STARTED | `--enable_sidecars`, foreground lifecycle and notifications; schedule, parallel, stop/resume/restart tests. |
| Marketplace, plugins, MCP, hooks | NOT STARTED | Ship unpacked Chrome DevTools MCP and Android Node wrapper; test local/remote MCP, OAuth, review and hook consent. |
| Built-in browser, picker, uploads/downloads, cookies | NOT STARTED | Android WebView tab/guest manager, safe navigation and per-site controls, multi-file approval and Add to Chat. |
| Voice dictation and Live Voice | NOT STARTED | Runtime microphone mediation and AudioWorklet/WebRTC lifecycle tests; no support claim until exercised on Android. |
| Remote Control and browser streaming | NOT STARTED | Pairing, reconnect, remote session list, stream and revocation through core RPC and Android transport. |
| Remote SSH | NOT STARTED | Android OpenSSH and upstream bootstrap/askpass flows; host-key, reconnect, project and terminal tests. WSL is Windows-only and not applicable. |
| Enterprise, MCP allowlists, custom CA, permissions | NOT STARTED | Preserve upstream policies; test blocked actions, loading races, account switching and custom CA paths. No eligibility bypass. |
| Computer use | NOT STARTED | New consent-gated Android Accessibility/UI Automator/MediaProjection backend implementing the desktop-helper contract. macOS/Windows helpers and flags are not reused. |
| Notifications and background execution | IN PROGRESS (legacy host only) | Existing foreground service requires M1 security/lifecycle revalidation, screen-off and process-death tests. |
| IDE integration | ADAPTED (planned) | Android editor/deep-link integration. The PC IDE installer itself is not an Android package and will not be emulated. |
| Application updates | NOT STARTED | Signed GitHub Releases and Android PackageInstaller confirmation with version/signature checks. |
| Chrome cookie import | LIMITATION | Android blocks access to Chrome's private cookie database. A user-mediated per-site sign-in/session flow is required; no sandbox bypass is planned. |
| WebAuthn/passkeys | NOT STARTED | Use Android WebView/WebAuthn where supported; external-browser fallback and remaining limitations must be documented. |

## Verification evidence

- M0 host suite: [Actions run 50278107785](https://github.com/SouhardyaMaybe/antigravity-android-2.42.0/actions/runs/50278107785) — passed.
- M0 pull request checks: [PR #1](https://github.com/SouhardyaMaybe/antigravity-android-2.42.0/pull/1) — push and pull-request suites passed.
- Official artifact and release guard: [Actions run 50279615815](https://github.com/SouhardyaMaybe/antigravity-android-2.42.0/actions/runs/50279615815) — official 2.42.0 archive verified with 380 hashed files, then intentionally stopped at the legacy-version guard before signing/packaging.

## Release rule

A release may be called **full parity** only when every row is either VERIFIED/ADAPTED or carries an explicit platform LIMITATION with a tested safe alternative. Until then, releases are development builds and must state unfinished rows prominently.
