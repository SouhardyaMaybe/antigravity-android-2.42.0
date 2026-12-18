#!/usr/bin/env python3
"""Assemble the verified, standard Antigravity 2.42.0 Android runtime."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile

RUNNER_DIR = os.path.dirname(os.path.abspath(__file__))
MODULES_DIR = os.path.dirname(RUNNER_DIR)
PROJECT_ROOT = os.path.dirname(MODULES_DIR)
sys.path.insert(0, os.path.join(MODULES_DIR, "core", "unpack"))
sys.path.insert(0, os.path.join(MODULES_DIR, "core", "bundle"))
sys.path.insert(0, os.path.join(MODULES_DIR, "core", "manifest"))
sys.path.insert(0, os.path.join(MODULES_DIR, "core", "validate"))
sys.path.insert(0, os.path.join(MODULES_DIR, "patches"))

import extractor
import assemble
import manifest_verifier
import pipeline
import checksum_checker

TARGET_SHA_NO_BYPASS = "e8905b04775aa02504ea63897f69517e58ffcbe23baaa81a0a4b25ea95e592ef"
EXPECTED_ARCHIVE_SHA = "0c1208bbbdaec55b5df080f0964d0ad9175d13e3d70def82fe4858d549d89175"
DEFAULT_DEST = "/data/user/0/com.agy/files/standalone_runtime"


def file_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prepare(dest_runtime_dir: str = DEFAULT_DEST, no_bypass: bool = True) -> bool:
    # The standard secure build always preserves upstream authentication gates.
    no_bypass = True
    target_sha = TARGET_SHA_NO_BYPASS

    print("=" * 60)
    print("  PREPARING ANTIGRAVITY 2.42.0 RUNTIME [STANDARD]")
    print("=" * 60)

    dest_runtime_dir = os.path.abspath(dest_runtime_dir)
    core_dir = os.path.join(MODULES_DIR, "core")
    archive_path = os.path.join(core_dir, "pristine", "language_server.tar.gz")
    checksum_checker.verify_checksum(archive_path, EXPECTED_ARCHIVE_SHA)

    tmp_dir = tempfile.mkdtemp(prefix="agy_staging_")
    app_base = "/data/user/0/com.agy.dev" if os.path.exists("/data/user/0/com.agy.dev") and os.access("/data/user/0/com.agy.dev", os.W_OK) else "/data/user/0/com.agy"
    cache_dir = os.environ.get("AGY_CACHE_DIR", os.path.join(app_base, "cache") if os.access(app_base, os.W_OK) else os.path.join(tempfile.gettempdir(), "agy_cache"))
    os.makedirs(cache_dir, exist_ok=True)
    cache_tag = f"language_server_patched_nobypass_{target_sha[:8]}"
    cached_patched = os.path.join(cache_dir, cache_tag)

    try:
        staged_bin = os.path.join(tmp_dir, "language_server")
        cache_valid = False
        if os.path.isfile(cached_patched):
            if file_sha256(cached_patched) == target_sha:
                cache_valid = True
                print(f"\n[1-2/4] Reusing cached patched core (SHA-256 verified: {target_sha[:8]}...)...")
                shutil.copyfile(cached_patched, staged_bin)
            else:
                print(f"\n[!] Cached core SHA mismatch; extracting and patching from verified upstream...")

        if not cache_valid:
            print("\n[1/4] Extracting pristine 2.42.0 core...")
            extractor.extract_core(archive_path, staged_bin)
            print(f"  [OK] Extracted: {os.path.getsize(staged_bin):,} bytes")

            print("\n[2/4] Applying standard compatibility patches (allow_missing=False)...")
            ok_patch = pipeline.run_pipeline(
                staged_bin,
                dry_run=False,
                verify=False,
                allow_missing=False,
                skip_gates=True,
            )
            if not ok_patch:
                raise RuntimeError("Compatibility patch pipeline failed")
            actual_sha = file_sha256(staged_bin)
            if actual_sha != target_sha:
                raise RuntimeError(f"Patched core hash mismatch: got {actual_sha}, expected {target_sha}")
            print(f"  [OK] Exact patched-core hash verified: {actual_sha}")
            try:
                shutil.copyfile(staged_bin, cached_patched)
            except Exception:
                pass

        print(f"\n[3/4] Assembling runtime assets -> {dest_runtime_dir}...")
        if os.path.exists(dest_runtime_dir):
            shutil.rmtree(dest_runtime_dir)
        manifest = assemble.assemble_runtime(staged_bin, core_dir, dest_runtime_dir)
        print(f"  [OK] Runtime assembled with {len(manifest['files'])} files")

        print("\n[4/4] Verifying destination manifest...")
        manifest_path = os.path.join(dest_runtime_dir, "manifest.json")
        if not manifest_verifier.verify_manifest(manifest_path, dest_runtime_dir):
            raise RuntimeError("Manifest verification failed on assembled runtime")
        if file_sha256(os.path.join(dest_runtime_dir, "bin", "liblanguage_server.so")) != target_sha:
            raise RuntimeError("Assembled core differs from the verified patched binary")
        print("  [OK] Runtime and core verified byte-for-byte")
        return True
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main():
    dest = DEFAULT_DEST
    for arg in sys.argv[1:]:
        if arg in ("--bypass", "--region-bypass", "--with-bypass"):
            raise SystemExit("region/authentication bypass builds are not supported")
        if arg in ("--no-bypass", "--nobypass", "--skip-gates", "--no-gates", "--standard"):
            continue
        if not arg.startswith("-"):
            dest = arg
    ok = prepare(dest, no_bypass=True)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
