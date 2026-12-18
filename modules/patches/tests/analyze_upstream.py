#!/usr/bin/env python3
"""Non-destructive per-module compatibility analysis for CI diagnostics."""
from __future__ import annotations

import json
import os
from pathlib import Path
import sys

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PATCHES_ROOT = os.path.dirname(TESTS_DIR)
sys.path.insert(0, PATCHES_ROOT)
sys.path.insert(0, os.path.join(PATCHES_ROOT, "engine"))
sys.path.insert(0, os.path.join(PATCHES_ROOT, "groups", "syscalls"))

import pipeline
import elf_scanner
import pclntab_scanner
import fchmodat


def fchmodat_diagnostics(data: bytearray) -> list[dict]:
    results = []
    bases = elf_scanner.find_elf_headers(data)
    for index, base in enumerate(bases):
        region_end = bases[index + 1] if index + 1 < len(bases) else len(data)
        text = elf_scanner.get_text_section(data, base)
        if text is None:
            results.append({"base": hex(base), "status": "no_text"})
            continue
        text_off, _ = text
        pcln = pclntab_scanner.find_pclntab(data, base, region_end)
        if pcln is None:
            results.append({"base": hex(base), "status": "no_pclntab"})
            continue
        found = pclntab_scanner.find_function(data, pcln, fchmodat.FUNC_NAME)
        if found is None:
            results.append({"base": hex(base), "status": "function_not_found"})
            continue
        entry_off, size = found
        start = text_off + entry_off
        body = bytes(data[start:start + size])
        status, relative, old_count, new_count = fchmodat.patch_in_body(body)
        results.append({
            "base": hex(base),
            "entry_off": hex(entry_off),
            "size": size,
            "status": status,
            "old_count": old_count,
            "new_count": new_count,
            "relative_off": relative,
        })
    return results


def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: analyze_upstream.py <language_server> <report.json>", file=sys.stderr)
        return 2
    target = Path(sys.argv[1])
    output = Path(sys.argv[2])
    data = bytearray(target.read_bytes())
    results = []
    for module in pipeline.ACTIVE_MODULES:
        name = module.__name__
        if name in ("cli_gate", "enterprise_auth"):
            results.append({"name": name, "status": "skipped_standard_build"})
            continue
        try:
            ok, info = module.apply(data, dry_run=True, allow_missing=True)
            results.append({"ok": ok, **info})
        except Exception as exc:
            results.append({"name": name, "ok": False, "status": "exception", "error": repr(exc)})
    report = {
        "target": str(target),
        "size": len(data),
        "sha256": pipeline.sha256_bytes(data),
        "dryRun": True,
        "modules": results,
        "fchmodatDiagnostics": fchmodat_diagnostics(data),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
