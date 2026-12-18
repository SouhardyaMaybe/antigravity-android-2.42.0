"""
crash_suppressor.py - ARMv8.0 compatibility for the 2.42.0 Go/C++ fail-fast check.

The upstream 2.42.0 binary checks AES/LSE/CRC/DotProd/FP16/RDM/RCPC/SHA2 in
one function and raises SIGILL when a feature is absent. Replace only the BL
that performs those checks with a branch to the function's normal epilogue.
The separate liblse_compat SIGILL handler supplies supported instruction
emulation, and the sigill_handler patch prevents Go from replacing it.
"""
from typing import Tuple, Dict, Any, List, Union

# First eight instructions of the 2.42.0 fail-fast function at 0xa95a4e4.
TARGET_CPU = bytes.fromhex(
    "fd7fbfa9f30b00f9fd030091545f2594d32f01900a609052688a44f9e903282a"
)
# At 0xa95a4f0, replace `bl 0xa9f2240` with `b 0xa95a558` (+0x68).
REPLACEMENT_CPU = bytes.fromhex(
    "fd7fbfa9f30b00f9fd0300911a000014d32f01900a609052688a44f9e903282a"
)
EXPECTED_COUNT = 1


def find_all(data: Union[bytes, bytearray, memoryview], pattern: bytes) -> List[int]:
    matches = []
    pos = 0
    while True:
        pos = data.find(pattern, pos)
        if pos == -1:
            break
        matches.append(pos)
        pos += len(pattern)
    return matches


def apply(data: bytearray, verify: bool = False, dry_run: bool = False, allow_missing: bool = False) -> Tuple[bool, Dict[str, Any]]:
    raw_cpu = find_all(data, TARGET_CPU)
    repl_cpu = find_all(data, REPLACEMENT_CPU)

    info = {
        "name": "failfast_cpu",
        "expected": EXPECTED_COUNT,
        "cpu_raw": [hex(x) for x in raw_cpu],
        "cpu_patched": [hex(x) for x in repl_cpu],
    }
    total = len(raw_cpu) + len(repl_cpu)

    if total == 0:
        if allow_missing:
            info["status"] = "skipped_missing"
            return True, info
        info["status"] = "missing_signature"
        return False, info
    if total != EXPECTED_COUNT:
        info["status"] = f"unexpected_count_{total}"
        return False, info

    if verify:
        ok = len(raw_cpu) == 0 and len(repl_cpu) == EXPECTED_COUNT
        info["status"] = "verified" if ok else "unverified"
        return ok, info

    if len(raw_cpu) == 0:
        info["status"] = "already_patched"
        return True, info

    if not dry_run:
        for pos in raw_cpu:
            data[pos:pos + len(REPLACEMENT_CPU)] = REPLACEMENT_CPU
        info["status"] = "patched"
    else:
        info["status"] = "dry_run"
    return True, info
