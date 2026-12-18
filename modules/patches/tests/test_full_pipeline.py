#!/usr/bin/env python3
"""Integration tests for the standard 2.42.0 compatibility patch pipeline."""
import json
import unittest
import os
import sys
import tempfile
import shutil

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
PATCHES_ROOT = os.path.dirname(TESTS_DIR)
MODULES_ROOT = os.path.dirname(PATCHES_ROOT)
sys.path.insert(0, PATCHES_ROOT)
sys.path.insert(0, os.path.join(MODULES_ROOT, "core", "unpack"))

import pipeline
import extractor
import cli_gate
import enterprise_auth

EXPECTED_FINAL_SHA = "e8905b04775aa02504ea63897f69517e58ffcbe23baaa81a0a4b25ea95e592ef"


class TestFullPipeline(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.archive_path = os.path.join(MODULES_ROOT, "core", "pristine", "language_server.tar.gz")
        self.staged_bin = os.path.join(self.tmp_dir, "language_server")
        extractor.extract_core(self.archive_path, self.staged_bin)

    def tearDown(self):
        shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_01_dry_run_pipeline(self):
        ok = pipeline.run_pipeline(self.staged_bin, dry_run=True, allow_missing=True, skip_gates=True)
        self.assertTrue(ok)

    def test_02_apply_and_verify(self):
        manifest_out = os.path.join(self.tmp_dir, "runtime.manifest.json")
        ok_apply = pipeline.run_pipeline(
            self.staged_bin,
            allow_missing=False,
            manifest_path=manifest_out,
            skip_gates=True,
        )
        self.assertTrue(ok_apply)
        self.assertTrue(os.path.isfile(manifest_out))

        with open(self.staged_bin, "rb") as f:
            final_sha = pipeline.sha256_bytes(f.read())
        self.assertEqual(final_sha, EXPECTED_FINAL_SHA)

        ok_verify = pipeline.run_pipeline(self.staged_bin, verify=True, allow_missing=False, skip_gates=True)
        self.assertTrue(ok_verify)

        ok_reapply = pipeline.run_pipeline(self.staged_bin, allow_missing=False, skip_gates=True)
        self.assertTrue(ok_reapply)

    def test_03_full_pipeline_without_allow_missing(self):
        ok = pipeline.run_pipeline(self.staged_bin, dry_run=True, allow_missing=False, skip_gates=True)
        self.assertTrue(ok)

    def test_04_standard_build_never_applies_auth_gates(self):
        with open(self.staged_bin, "rb") as f:
            original = bytearray(f.read())
        cli_before, _ = cli_gate.scan(original)
        enterprise_before, _ = enterprise_auth.scan(original)
        self.assertEqual(cli_before, [m.start(1) for m in cli_gate.SIG_CLI_RAW.finditer(original)])
        self.assertEqual(enterprise_before, [m.start(1) for m in enterprise_auth.SIG_MGR_RAW.finditer(original)])

        manifest_out = os.path.join(self.tmp_dir, "standard.manifest.json")
        ok = pipeline.run_pipeline(self.staged_bin, skip_gates=True, allow_missing=False, manifest_path=manifest_out)
        self.assertTrue(ok)
        with open(self.staged_bin, "rb") as f:
            patched = bytearray(f.read())
        cli_after, _ = cli_gate.scan(patched)
        enterprise_after, _ = enterprise_auth.scan(patched)
        self.assertEqual(cli_after, cli_before)
        self.assertEqual(enterprise_after, enterprise_before)

        report = json.loads(open(manifest_out, encoding="utf-8").read())
        statuses = {group["name"]: group.get("status") for group in report["groups"]}
        self.assertEqual(statuses["cli_gate"], "skipped_no_bypass")
        self.assertEqual(statuses["enterprise_auth"], "skipped_no_bypass")


if __name__ == "__main__":
    unittest.main()
