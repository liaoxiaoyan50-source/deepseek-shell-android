#!/usr/bin/env python3
"""Remove non-runtime build residue from an embedded Debian tar.gz without unpacking it.

The archive is streamed member-by-member so ownership, modes, symlinks and hard links stay
in the tar metadata. Runtime binaries and native modules are deliberately retained.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import os
import posixpath
import sys
import tarfile
from pathlib import Path

REMOVE_TREES = (
    "var/cache/apt",
    "var/cache/debconf",
    "var/lib/apt/lists",
    "var/log",
    "root/.npm",
    "tmp",
    "usr/share/doc",
    "usr/share/man",
    "usr/share/info",
)
NODE_MODULES_ROOT = "usr/lib/node_modules/"
REMOVE_NODE_SUFFIXES = (".ts", ".map", ".d.ts", ".d.mts", ".d.cts", ".md", ".pdb")
PRESERVE_TREE_DIRECTORIES = {"var/cache/apt", "var/cache/debconf", "var/lib/apt/lists", "var/log", "tmp", "usr/share/doc", "usr/share/man", "usr/share/info"}

# Each tuple lists acceptable archive paths for one required capability; a capability is
# satisfied when ANY of its alternatives survives. Debian bookworm is usr-merged
# (/bin -> usr/bin), so `docker export` emits `usr/bin/sh`, never `bin/sh`. Matching on one
# literal path made the real archive fail the guard even though the shell was present, so
# each capability accepts every path it is legitimately produced under.
REQUIRED_GROUPS = (
    ("usr/bin/sh", "bin/sh", "usr/bin/dash", "bin/dash"),
    ("usr/bin/node", "usr/local/bin/node"),
    ("usr/bin/dsh", "usr/local/bin/dsh"),
    ("etc/passwd",),
)
_ALL_REQUIRED = {name for group in REQUIRED_GROUPS for name in group}


def normalized_name(name: str) -> str:
    # Docker exports commonly prefix members with "./". Normalize only the archive path;
    # do not follow or rewrite symlinks.
    name = name.replace("\\", "/")
    while name.startswith("./"):
        name = name[2:]
    name = name.lstrip("/")
    normalized = posixpath.normpath(name)
    return "" if normalized == "." else normalized


def should_remove(name: str, is_directory: bool = False) -> bool:
    if not name:
        return False
    for tree in REMOVE_TREES:
        if name == tree:
            return not (is_directory and tree in PRESERVE_TREE_DIRECTORIES)
        if name.startswith(tree + "/"):
            return True
    if name.startswith(NODE_MODULES_ROOT) and name.endswith(REMOVE_NODE_SUFFIXES):
        return True
    return False


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def prune_archive(archive_path: Path, sha_path: Path) -> None:
    if not archive_path.is_file() or archive_path.stat().st_size == 0:
        raise ValueError(f"runtime archive missing or empty: {archive_path}")
    if archive_path.resolve() == sha_path.resolve():
        raise ValueError("archive and SHA-256 sidecar must be different files")

    temp_archive = archive_path.with_name(archive_path.name + ".slimming")
    temp_sha = sha_path.with_name(sha_path.name + ".slimming")
    before_bytes = archive_path.stat().st_size
    removed_entries = 0
    removed_logical_bytes = 0
    retained_required: set[str] = set()

    try:
        with archive_path.open("rb") as source_raw, temp_archive.open("wb") as output_raw:
            with gzip.GzipFile(fileobj=source_raw, mode="rb") as source_gzip:
                with tarfile.open(fileobj=source_gzip, mode="r|") as source_tar:
                    with gzip.GzipFile(
                        fileobj=output_raw, mode="wb", compresslevel=9, mtime=0, filename=""
                    ) as output_gzip:
                        with tarfile.open(
                            fileobj=output_gzip, mode="w|", format=tarfile.PAX_FORMAT
                        ) as output_tar:
                            for member in source_tar:
                                name = normalized_name(member.name)
                                if should_remove(name, member.isdir()):
                                    removed_entries += 1
                                    removed_logical_bytes += max(member.size, 0)
                                    continue

                                if name in _ALL_REQUIRED:
                                    retained_required.add(name)

                                if member.isfile():
                                    member_stream = source_tar.extractfile(member)
                                    if member_stream is None:
                                        raise OSError(f"could not read tar member: {member.name}")
                                    with member_stream:
                                        output_tar.addfile(member, member_stream)
                                else:
                                    # Preserve directory, symlink, hard-link and device metadata.
                                    output_tar.addfile(member)

        # A capability is present when any of its accepted paths survived.
        missing = [
            " | ".join(group)
            for group in REQUIRED_GROUPS
            if not (set(group) & retained_required)
        ]
        if missing:
            raise ValueError(
                "slimming would produce an unusable rootfs; missing one of: " + "; ".join(missing)
            )

        # Fully decompress once to verify the gzip trailer/CRC before replacing the original.
        with gzip.open(temp_archive, "rb") as check_stream:
            while check_stream.read(8 * 1024 * 1024):
                pass

        os.replace(temp_archive, archive_path)
        digest = sha256_file(archive_path)
        temp_sha.write_text(digest + "\n", encoding="ascii")
        os.replace(temp_sha, sha_path)

        after_bytes = archive_path.stat().st_size
        saved = before_bytes - after_bytes
        print(
            f"Embedded Debian archive slimmed: {before_bytes:,} -> {after_bytes:,} bytes "
            f"({saved:+,} bytes, {removed_entries} entries / "
            f"{removed_logical_bytes:,} uncompressed bytes removed)"
        )
        print(f"Updated SHA-256: {digest}")
    finally:
        temp_archive.unlink(missing_ok=True)
        temp_sha.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path, help="debian-arm64.tar.gz runtime archive")
    parser.add_argument("sha256", type=Path, help="matching SHA-256 sidecar file")
    args = parser.parse_args()
    try:
        prune_archive(args.archive, args.sha256)
    except (OSError, ValueError, tarfile.TarError, EOFError, gzip.BadGzipFile) as exc:
        print(f"runtime archive slimming failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
