# Upstream provenance and artifact preparation

`prepare_upstream.py` downloads the official Antigravity App artifact pinned in `config/upstream-2.42.0.json`, verifies its size and SHA-256, and selectively extracts only the backend, Electron ASAR, and unpacked assets needed by the Android port.

```bash
python3 modules/upstream/prepare_upstream.py --out build/upstream
```

The output retains the verified archive for the existing core pipeline, writes `language_server`, `app.asar`, `app.asar.unpacked/`, and records every extracted regular file in `upstream-manifest.json`.

Safety properties:

- HTTPS-only official source with bounded retries and a `.part` download.
- Mandatory archive and component size/SHA-256 checks.
- No full/blind Electron extraction.
- Relative-path containment checks for every output.
- Only regular files, directories, and contained relative symlinks are accepted.
- The final manifest is replaced atomically.

`assert_version_ready.py` is a release guard. It deliberately fails while legacy version/checksum declarations remain, preventing an old core from being packaged as Antigravity App 2.42.0.

Tests use synthetic archives and never download or execute the upstream core:

```bash
python3 modules/upstream/tests/test_prepare_upstream.py
```
