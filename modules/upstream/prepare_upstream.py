#!/usr/bin/env python3
"""Download, verify, and selectively extract the pinned Antigravity App artifact.

The official archive is never extracted blindly. Only locked components and the
unpacked Electron asset tree are materialized; paths, file types, hashes, and
sizes are validated before the output manifest is written.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import tarfile
import tempfile
import time
import urllib.request

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LOCK = PROJECT_ROOT / "config" / "upstream-2.42.0.json"
DOWNLOAD_RETRIES = 3
IO_CHUNK = 1024 * 1024


class UpstreamError(RuntimeError):
    """A lock, download, archive, or output validation failure."""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(IO_CHUNK), b""):
            digest.update(chunk)
    return digest.hexdigest()


def require_sha256(value: object, field: str) -> str:
    if not isinstance(value, str) or len(value) != 64:
        raise UpstreamError(f"{field} must be a SHA-256 hex string")
    try:
        bytes.fromhex(value)
    except ValueError as exc:
        raise UpstreamError(f"{field} must be a SHA-256 hex string") from exc
    return value.lower()


def load_lock(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UpstreamError(f"cannot read upstream lock {path}: {exc}") from exc
    if data.get("schema") != 1:
        raise UpstreamError("unsupported upstream lock schema")
    if data.get("product") != "Antigravity App" or not data.get("version"):
        raise UpstreamError("lock must identify Antigravity App and a version")
    if not str(data.get("buildId", "")).isdigit():
        raise UpstreamError("buildId must be numeric")

    archive = data.get("archive")
    if not isinstance(archive, dict):
        raise UpstreamError("archive definition is missing")
    if not archive.get("url", "").startswith("https://"):
        raise UpstreamError("archive URL must use HTTPS")
    if not archive.get("filename") or PurePosixPath(archive["filename"]).name != archive["filename"]:
        raise UpstreamError("archive filename must not contain directories")
    require_sha256(archive.get("sha256"), "archive.sha256")
    if not isinstance(archive.get("size"), int) or archive["size"] <= 0:
        raise UpstreamError("archive.size must be a positive integer")

    components = data.get("components")
    if not isinstance(components, dict) or not components:
        raise UpstreamError("components must be a non-empty object")
    for name, component in components.items():
        if not isinstance(component, dict):
            raise UpstreamError(f"component {name} must be an object")
        _safe_relative(component.get("archivePath"), f"components.{name}.archivePath")
        _safe_relative(component.get("outputPath"), f"components.{name}.outputPath")
        require_sha256(component.get("sha256"), f"components.{name}.sha256")
        if not isinstance(component.get("size"), int) or component["size"] <= 0:
            raise UpstreamError(f"components.{name}.size must be positive")

    trees = data.get("assetTrees", [])
    if not isinstance(trees, list):
        raise UpstreamError("assetTrees must be an array")
    for index, tree in enumerate(trees):
        if not isinstance(tree, dict):
            raise UpstreamError(f"assetTrees[{index}] must be an object")
        _safe_relative(tree.get("archivePath"), f"assetTrees[{index}].archivePath")
        _safe_relative(tree.get("outputPath"), f"assetTrees[{index}].outputPath")
    return data


def _safe_relative(value: object, field: str) -> PurePosixPath:
    if not isinstance(value, str) or not value or value.startswith("/") or "\\" in value:
        raise UpstreamError(f"{field} must be a non-empty relative POSIX path")
    path = PurePosixPath(value)
    if any(part in ("", ".", "..") for part in path.parts):
        raise UpstreamError(f"{field} contains an unsafe path component")
    return path


def download_archive(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(destination.suffix + ".part")
    for attempt in range(1, DOWNLOAD_RETRIES + 1):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "Antigravity-Android-Builder/1"})
            with urllib.request.urlopen(request, timeout=60) as response, partial.open("wb") as output:
                shutil.copyfileobj(response, output, IO_CHUNK)
            os.replace(partial, destination)
            return
        except Exception as exc:
            partial.unlink(missing_ok=True)
            if attempt == DOWNLOAD_RETRIES:
                raise UpstreamError(f"download failed after {DOWNLOAD_RETRIES} attempts: {exc}") from exc
            time.sleep(attempt * 2)


def verify_file(path: Path, expected_sha256: str, expected_size: int, label: str) -> None:
    if not path.is_file():
        raise UpstreamError(f"missing {label}: {path}")
    actual_size = path.stat().st_size
    if actual_size != expected_size:
        raise UpstreamError(f"{label} size mismatch: got {actual_size}, expected {expected_size}")
    actual_hash = sha256_file(path)
    if actual_hash != expected_sha256:
        raise UpstreamError(f"{label} SHA-256 mismatch: got {actual_hash}, expected {expected_sha256}")


def _member_output(root: Path, relative: PurePosixPath) -> Path:
    destination = (root / Path(*relative.parts)).resolve()
    root_resolved = root.resolve()
    if destination != root_resolved and root_resolved not in destination.parents:
        raise UpstreamError(f"archive output escapes destination: {relative}")
    return destination


def _write_regular(tar: tarfile.TarFile, member: tarfile.TarInfo, destination: Path) -> None:
    source = tar.extractfile(member)
    if source is None:
        raise UpstreamError(f"cannot read archive member {member.name}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with source, destination.open("wb") as output:
        shutil.copyfileobj(source, output, IO_CHUNK)
    os.chmod(destination, member.mode & 0o777)


def _write_symlink(member: tarfile.TarInfo, destination: Path, tree_root: Path) -> None:
    target = PurePosixPath(member.linkname)
    if target.is_absolute() or any(part in ("", ".", "..") for part in target.parts):
        raise UpstreamError(f"unsafe symlink target in {member.name}: {member.linkname}")
    resolved = (destination.parent / Path(*target.parts)).resolve()
    tree_resolved = tree_root.resolve()
    if resolved != tree_resolved and tree_resolved not in resolved.parents:
        raise UpstreamError(f"symlink leaves asset tree in {member.name}: {member.linkname}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.is_symlink() or destination.exists():
        destination.unlink()
    destination.symlink_to(member.linkname)


def extract_locked(archive_path: Path, lock: dict, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    extracted = {}
    with tarfile.open(archive_path, "r:gz") as tar:
        members = {member.name: member for member in tar.getmembers()}
        for name, component in lock["components"].items():
            archive_path_name = component["archivePath"]
            member = members.get(archive_path_name)
            if member is None or not member.isfile():
                raise UpstreamError(f"component {name} is missing or not a regular file: {archive_path_name}")
            output = _member_output(out_dir, PurePosixPath(component["outputPath"]))
            _write_regular(tar, member, output)
            verify_file(output, component["sha256"], component["size"], f"component {name}")
            extracted[component["outputPath"]] = {
                "sha256": sha256_file(output),
                "size": output.stat().st_size,
                "source": archive_path_name,
            }

        for tree in lock["assetTrees"]:
            archive_root = tree["archivePath"].rstrip("/")
            output_root = _member_output(out_dir, PurePosixPath(tree["outputPath"]))
            prefix = archive_root + "/"
            selected = [member for member in members.values() if member.name == archive_root or member.name.startswith(prefix)]
            if not selected:
                raise UpstreamError(f"asset tree is empty: {archive_root}")
            for member in selected:
                relative = member.name[len(prefix):] if member.name.startswith(prefix) else ""
                if not relative:
                    output_root.mkdir(parents=True, exist_ok=True)
                    continue
                relative_path = _safe_relative(relative, f"asset member {member.name}")
                destination = _member_output(output_root, relative_path)
                if member.isdir():
                    destination.mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    _write_regular(tar, member, destination)
                    extracted[str(destination.relative_to(out_dir))] = {
                        "sha256": sha256_file(destination),
                        "size": destination.stat().st_size,
                        "source": member.name,
                    }
                elif member.issym():
                    _write_symlink(member, destination, output_root)
                else:
                    raise UpstreamError(f"unsupported member type in asset tree: {member.name}")
    return extracted


def prepare(lock_path: Path, out_dir: Path, archive_path: Path | None = None) -> dict:
    lock = load_lock(lock_path)
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    workspace = tempfile.TemporaryDirectory(prefix="agy-upstream-", dir=out_dir.parent)
    try:
        work = Path(workspace.name)
        archived_copy = out_dir / lock["archive"]["filename"]
        archive = archive_path.resolve() if archive_path is not None else None
        if archive is None and archived_copy.is_file():
            try:
                verify_file(archived_copy, lock["archive"]["sha256"], lock["archive"]["size"], "cached upstream archive")
                archive = archived_copy
                print("[upstream] reusing hash-verified cached archive")
            except UpstreamError as exc:
                print(f"[upstream] cached archive rejected: {exc}")
                archived_copy.unlink()
        if archive is None:
            archive = work / lock["archive"]["filename"]
            download_archive(lock["archive"]["url"], archive)
        verify_file(archive, lock["archive"]["sha256"], lock["archive"]["size"], "upstream archive")
        if archive != archived_copy:
            shutil.copyfile(archive, archived_copy)
        extracted = extract_locked(archived_copy, lock, out_dir)
        manifest = {
            "schema": 1,
            "product": lock["product"],
            "version": lock["version"],
            "buildId": lock["buildId"],
            "electronVersion": lock["electronVersion"],
            "archive": {
                "url": lock["archive"]["url"],
                "sha256": lock["archive"]["sha256"],
                "size": lock["archive"]["size"],
            },
            "files": extracted,
        }
        manifest_path = out_dir / "upstream-manifest.json"
        temporary = manifest_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(temporary, manifest_path)
        return manifest
    finally:
        workspace.cleanup()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, default=DEFAULT_LOCK)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--archive", type=Path, help="Use a local archive instead of downloading (verification/testing only)")
    args = parser.parse_args()
    try:
        manifest = prepare(args.lock, args.out, args.archive)
    except UpstreamError as exc:
        print(f"[upstream] ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"[upstream] verified {manifest['product']} {manifest['version']} ({manifest['buildId']})")
    print(f"[upstream] wrote {len(manifest['files'])} hashed files and upstream-manifest.json to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
