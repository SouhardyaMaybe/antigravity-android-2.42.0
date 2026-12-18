#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

MODULE_ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = MODULE_ROOT.parents[1]
sys.path.insert(0, str(MODULE_ROOT))

import prepare_upstream


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class PrepareUpstreamTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.language_server = b"\x7fELF-test-language-server"
        self.app_asar = b"test-app-asar"
        self.asset = b"module.exports = 42;\n"

    def tearDown(self):
        self.temp.cleanup()

    def make_fixture(self, linkname: str = "file.js") -> tuple[Path, Path]:
        archive = self.root / "Antigravity.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            for name, data in (
                ("Antigravity-arm64/resources/bin/language_server", self.language_server),
                ("Antigravity-arm64/resources/app.asar", self.app_asar),
                ("Antigravity-arm64/resources/app.asar.unpacked/node_modules/tool/file.js", self.asset),
            ):
                info = tarfile.TarInfo(name)
                info.size = len(data)
                info.mode = 0o755
                tar.addfile(info, io.BytesIO(data))
            link = tarfile.TarInfo("Antigravity-arm64/resources/app.asar.unpacked/node_modules/tool/link.js")
            link.type = tarfile.SYMTYPE
            link.linkname = linkname
            tar.addfile(link)

        lock = {
            "schema": 1,
            "product": "Antigravity App",
            "version": "2.42.0",
            "buildId": "6194469217894400",
            "electronVersion": "44.9.1",
            "archive": {
                "url": "https://example.invalid/Antigravity.tar.gz",
                "filename": "Antigravity.tar.gz",
                "sha256": prepare_upstream.sha256_file(archive),
                "size": archive.stat().st_size,
            },
            "components": {
                "languageServer": {
                    "archivePath": "Antigravity-arm64/resources/bin/language_server",
                    "outputPath": "language_server",
                    "sha256": sha256_bytes(self.language_server),
                    "size": len(self.language_server),
                },
                "appAsar": {
                    "archivePath": "Antigravity-arm64/resources/app.asar",
                    "outputPath": "app.asar",
                    "sha256": sha256_bytes(self.app_asar),
                    "size": len(self.app_asar),
                },
            },
            "assetTrees": [
                {
                    "archivePath": "Antigravity-arm64/resources/app.asar.unpacked",
                    "outputPath": "app.asar.unpacked",
                }
            ],
        }
        lock_path = self.root / "lock.json"
        lock_path.write_text(json.dumps(lock), encoding="utf-8")
        return lock_path, archive

    def test_locked_preparation_and_manifest(self):
        lock, archive = self.make_fixture()
        output = self.root / "output"
        manifest = prepare_upstream.prepare(lock, output, archive)

        self.assertEqual((output / "language_server").read_bytes(), self.language_server)
        self.assertEqual((output / "app.asar").read_bytes(), self.app_asar)
        asset = output / "app.asar.unpacked" / "node_modules" / "tool" / "file.js"
        self.assertEqual(asset.read_bytes(), self.asset)
        self.assertTrue((asset.parent / "link.js").is_symlink())
        self.assertEqual(os.readlink(asset.parent / "link.js"), "file.js")
        self.assertEqual(manifest["files"]["language_server"]["sha256"], sha256_bytes(self.language_server))
        self.assertIn("app.asar.unpacked/node_modules/tool/file.js", manifest["files"])
        self.assertEqual((output / "upstream-manifest.json").is_file(), True)

    def test_verified_archive_is_reused_without_download(self):
        lock, archive = self.make_fixture()
        output = self.root / "output"
        prepare_upstream.prepare(lock, output, archive)
        with mock.patch.object(prepare_upstream, "download_archive", side_effect=AssertionError("unexpected download")):
            manifest = prepare_upstream.prepare(lock, output)
        self.assertEqual(manifest["archive"]["sha256"], prepare_upstream.sha256_file(output / "Antigravity.tar.gz"))

    def test_archive_hash_mismatch_fails_closed(self):
        lock, archive = self.make_fixture()
        with archive.open("ab") as stream:
            stream.write(b"tampered")
        with self.assertRaises(prepare_upstream.UpstreamError):
            prepare_upstream.prepare(lock, self.root / "output", archive)

    def test_component_hash_mismatch_fails_closed(self):
        lock, archive = self.make_fixture()
        data = json.loads(lock.read_text(encoding="utf-8"))
        data["components"]["languageServer"]["sha256"] = "0" * 64
        lock.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaises(prepare_upstream.UpstreamError):
            prepare_upstream.prepare(lock, self.root / "output", archive)

    def test_absolute_symlink_is_rejected(self):
        lock, archive = self.make_fixture(linkname="/tmp/escape")
        with self.assertRaises(prepare_upstream.UpstreamError):
            prepare_upstream.prepare(lock, self.root / "output", archive)

    def test_parent_symlink_is_rejected(self):
        lock, archive = self.make_fixture(linkname="../../escape")
        with self.assertRaises(prepare_upstream.UpstreamError):
            prepare_upstream.prepare(lock, self.root / "output", archive)

    def test_production_lock_is_valid_and_pinned(self):
        lock = prepare_upstream.load_lock(PROJECT_ROOT / "config" / "upstream-2.42.0.json")
        self.assertEqual(lock["version"], "2.42.0")
        self.assertEqual(lock["buildId"], "6194469217894400")
        self.assertEqual(lock["archive"]["size"], 226212103)
        self.assertEqual(lock["components"]["languageServer"]["size"], 263934952)
        self.assertTrue(lock["archive"]["url"].startswith("https://storage.googleapis.com/antigravity-public/"))


if __name__ == "__main__":
    unittest.main()
