#!/usr/bin/env python3
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PATCHES_ROOT = os.path.dirname(TESTS_DIR)
sys.path.insert(0, os.path.join(PATCHES_ROOT, "engine"))
sys.path.insert(0, os.path.join(PATCHES_ROOT, "groups", "syscalls"))

import pclntab_scanner
import fchmodat


class SyscallPatchTests(unittest.TestCase):
    def test_fchmodat_allows_existing_legacy_immediate(self):
        old = pclntab_scanner.encode_movz_x0(fchmodat.FCHMODAT2_IMM)
        new = pclntab_scanner.encode_movz_x0(fchmodat.FCHMODAT_IMM)
        body = b"prefix" + old + b"middle" + new + b"suffix"
        status, relative, old_count, new_count = fchmodat.patch_in_body(body)
        self.assertEqual(status, "patch")
        self.assertEqual(relative, 6)
        self.assertEqual(old_count, 1)
        self.assertEqual(new_count, 1)

    def test_fchmodat_replacement_preserves_existing_legacy_immediate(self):
        old = pclntab_scanner.encode_movz_x0(fchmodat.FCHMODAT2_IMM)
        new = pclntab_scanner.encode_movz_x0(fchmodat.FCHMODAT_IMM)
        body = bytearray(b"prefix" + old + b"middle" + new + b"suffix")
        status, relative, _, _ = fchmodat.patch_in_body(body)
        self.assertEqual(status, "patch")
        body[relative:relative + 4] = new
        self.assertEqual(body.count(old), 0)
        self.assertEqual(body.count(new), 2)

    def test_fchmodat_detects_already_patched(self):
        new = pclntab_scanner.encode_movz_x0(fchmodat.FCHMODAT_IMM)
        status, _, old_count, new_count = fchmodat.patch_in_body(b"prefix" + new + new)
        self.assertEqual(status, "already")
        self.assertEqual(old_count, 0)
        self.assertEqual(new_count, 2)


if __name__ == "__main__":
    unittest.main()
