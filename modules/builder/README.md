# Gradle-free Android APK builder

This module compiles and packages the Android host without Gradle or Android Studio. **GitHub Actions is the only supported build environment for this repository.**

## Pipeline

```text
config/app.env + AndroidManifest.xml
  -> 01_gen_config.py       BuildConfig.java, generated resources, target manifest
  -> 02_r_java.sh           aapt resource IDs
  -> 03_compile_java.sh     javac Java 8 classes via @java_sources.txt
  -> 04_dex.sh              D8/R8 classes.dex via @class_files.txt
  -> 05_stage_assets.py     verified runtime and Bionic assets; core serves its own UI
  -> 06_package.sh          aapt + streamed ZIP asset injection
  -> align.py               system zipalign or pure-Python fallback
  -> 08_sign.sh             private release identity from AGY_RELEASE_* secrets
  -> 09_verify.sh           apksigner verification
```

`modules/upstream/prepare_upstream.py` runs before this pipeline in Actions. It verifies the locked Antigravity App 2.42.0 artifact and places that archive at `modules/core/pristine/language_server.tar.gz` in the CI workspace.

## Version guard

`modules/upstream/assert_version_ready.py` runs before compilation and refuses packaging unless:

- `APP_VERSION_NAME` and `CORE_VERSION` equal the locked upstream version;
- the core archive checksum equals the official 2.42.0 archive; and
- the pristine binary checksum equals the official 2.42.0 `language_server`.

This prevents an imported legacy core from being released under the 2.42.0 name.

## Standard secure build only

The builder always sets `NO_BYPASS=1` and `SKIP_GATES=1`. Region/authentication-bypass arguments are rejected. Original Google account, enterprise, and plugin review checks remain enabled.

## Signing contract

`08_sign.sh` has no development-key fallback. It requires:

- `AGY_RELEASE_KEYSTORE` — path to a private keystore created outside Git;
- `AGY_RELEASE_KEY_ALIAS`;
- `AGY_RELEASE_KEY_PASS`;
- `AGY_RELEASE_STORE_PASS`.

GitHub Actions decodes `AGY_RELEASE_KEYSTORE_BASE64` into `RUNNER_TEMP` with mode `0600`. The keystore and passwords must never be committed or printed.

## Actions usage

Use `.github/workflows/test.yml` for host-safe tests and `.github/workflows/build.yml` for manual or tagged builds. The build publishes `antigravity.apk`, `SHA256SUMS.txt`, and `upstream-manifest.json` only after tests, upstream verification, the version guard, packaging, signing, and `apksigner verify` succeed.

## Host tools

- Python 3.11 in CI
- OpenJDK 17
- Node.js 22 for web syntax checks
- `aapt`, `apksigner`, and optionally `zipalign` (the Python fallback is tested)
- Bundled, hash-pinned `tools/android.jar` and `tools/r8.jar`

Argument files prevent `ARG_MAX` failures. The ZIP aligner copies raw compressed streams without decompressing them. Generated resources stay under `build/` and do not dirty the source tree.
