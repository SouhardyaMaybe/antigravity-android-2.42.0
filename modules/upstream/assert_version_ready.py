#!/usr/bin/env python3
"""Prevent a legacy runtime from being packaged as the locked upstream release."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def read_env(path: Path) -> dict[str, str]:
    values = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, default=PROJECT_ROOT / "config" / "upstream-2.42.0.json")
    args = parser.parse_args()
    lock = json.loads(args.lock.read_text(encoding="utf-8"))
    expected = lock["version"]
    app = read_env(PROJECT_ROOT / "config" / "app.env")
    core = read_env(PROJECT_ROOT / "modules" / "core" / "spec" / "version.env")
    problems = []
    if app.get("APP_VERSION_NAME") != expected:
        problems.append(f"config/app.env APP_VERSION_NAME={app.get('APP_VERSION_NAME')!r}, expected {expected!r}")
    if core.get("CORE_VERSION") != expected:
        problems.append(f"modules/core/spec/version.env CORE_VERSION={core.get('CORE_VERSION')!r}, expected {expected!r}")
    if app.get("CORE_TRANSPORT") != "dynamic-http-bootstrap":
        problems.append("config/app.env CORE_TRANSPORT is not 'dynamic-http-bootstrap'; M1 host integration is incomplete")
    if app.get("GATEWAY_AUTH_REQUIRED") != "1":
        problems.append("config/app.env GATEWAY_AUTH_REQUIRED is not '1'; authenticated IPC is incomplete")
    checksums = json.loads((PROJECT_ROOT / "modules" / "core" / "spec" / "checksums.json").read_text(encoding="utf-8"))
    if checksums.get("archive", {}).get("sha256") != lock["archive"]["sha256"]:
        problems.append("core archive checksum is not the locked 2.42.0 upstream archive")
    if checksums.get("binary", {}).get("sha256") != lock["components"]["languageServer"]["sha256"]:
        problems.append("core binary checksum is not the locked 2.42.0 language_server")
    if problems:
        for problem in problems:
            print(f"[version-guard] {problem}")
        print("[version-guard] refusing to package a legacy runtime as the requested upstream release")
        return 1
    print(f"[version-guard] runtime and app versions match Antigravity App {expected}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
