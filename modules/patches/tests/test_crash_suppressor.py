#!/usr/bin/env python3
import os
import sys
import unittest

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
MODULES_DIR = os.path.abspath(os.path.join(TESTS_DIR, ".."))
sys.path.insert(0, os.path.join(MODULES_DIR, "groups", "failfast"))

import crash_suppressor


class CrashSuppressorTests(unittest.TestCase):
    def test_signature_and_branch(self):
        self.assertEqual(len(crash_suppressor.TARGET_CPU), 32)
        self.assertEqual(len(crash_suppressor.REPLACEMENT_CPU), 32)
        self.assertEqual(crash_suppressor.REPLACEMENT_CPU[12:16], bytes.fromhex("1a000014"))
        self.assertEqual(crash_suppressor.EXPECTED_COUNT, 1)

    def test_apply_verify_and_idempotence(self):
        data = bytearray(b"header" + crash_suppressor.TARGET_CPU + b"trailer")
        ok, info = crash_suppressor.apply(data, dry_run=True)
        self.assertTrue(ok)
        self.assertEqual(info["status"], "dry_run")
        self.assertIn(crash_suppressor.TARGET_CPU, data)

        ok, info = crash_suppressor.apply(data)
        self.assertTrue(ok)
        self.assertEqual(info["status"], "patched")
        self.assertNotIn(crash_suppressor.TARGET_CPU, data)
        self.assertIn(crash_suppressor.REPLACEMENT_CPU, data)

        ok, info = crash_suppressor.apply(data, verify=True)
        self.assertTrue(ok)
        self.assertEqual(info["status"], "verified")

        ok, info = crash_suppressor.apply(data)
        self.assertTrue(ok)
        self.assertEqual(info["status"], "already_patched")

    def test_missing_signature_fails_closed(self):
        ok, info = crash_suppressor.apply(bytearray(b"unrelated"), allow_missing=False)
        self.assertFalse(ok)
        self.assertEqual(info["status"], "missing_signature")


if __name__ == "__main__":
    unittest.main()
