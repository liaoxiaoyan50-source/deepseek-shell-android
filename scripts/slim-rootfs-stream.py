#!/usr/bin/env python3
"""Stream-filter a `docker export` tarball, dropping build-only payload.

Reads an uncompressed tar stream on stdin, writes an uncompressed tar stream on
stdout, so it can sit directly in the build pipeline:

    docker export "$CONTAINER" | python3 slim-rootfs-stream.py | gzip -9 -n > out.tgz

Removing the compiler/headers/sourcemaps/Windows symbols before compression keeps
the shipped archive small and makes first-run extraction much faster. Shared runtime
libraries (libstdc++6, libgcc-s1, libc6) and native .node modules are untouched, so
node-pty/koffi/sharp keep working.
"""
import posixpath
import sys
import tarfile

REMOVE_TREES = (
    "usr/include",
    "usr/share/doc",
    "usr/share/man",
    "usr/share/info",
    "root/.npm",
    "tmp/node-compile-cache",
)
GCC_ROOT = "usr/lib/gcc/"
TOOLCHAIN_BIN_PREFIXES = (
    "usr/bin/aarch64-linux-gnu-gcc",
    "usr/bin/aarch64-linux-gnu-g++",
    "usr/bin/aarch64-linux-gnu-cpp",
    "usr/bin/aarch64-linux-gnu-ld",
    "usr/bin/aarch64-linux-gnu-lto-dump",
    "usr/bin/gcc",
    "usr/bin/g++",
    "usr/bin/cpp",
    "usr/bin/lto-dump",
)
REMOVE_SUFFIXES = (".js.map", ".ts", ".d.ts", ".d.mts", ".d.cts", ".pdb")
REMOVE_LIB_PREFIXES = (
    "usr/lib/aarch64-linux-gnu/libasan",
    "usr/lib/aarch64-linux-gnu/libtsan",
    "usr/lib/aarch64-linux-gnu/libubsan",
    "usr/lib/aarch64-linux-gnu/liblsan",
)


def normalized(name: str) -> str:
    name = name.replace("\\", "/")
    while name.startswith("./"):
        name = name[2:]
    name = name.lstrip("/")
    value = posixpath.normpath(name)
    return "" if value == "." else value


def drop(name: str) -> bool:
    if not name:
        return False
    for tree in REMOVE_TREES:
        if name == tree or name.startswith(tree + "/"):
            return True
    if name.startswith(GCC_ROOT):
        return not name.endswith("/")
    for prefix in TOOLCHAIN_BIN_PREFIXES:
        if name == prefix or name.startswith(prefix + "-"):
            return True
    for prefix in REMOVE_LIB_PREFIXES:
        if name.startswith(prefix):
            return True
    if name.startswith("usr/lib/") and name.endswith(".a"):
        return True
    return any(name.endswith(suffix) for suffix in REMOVE_SUFFIXES)


def main() -> int:
    removed = 0
    removed_bytes = 0
    total = 0
    with tarfile.open(fileobj=sys.stdin.buffer, mode="r|") as src:
        with tarfile.open(
            fileobj=sys.stdout.buffer, mode="w|", format=tarfile.PAX_FORMAT
        ) as dst:
            for member in src:
                total += 1
                name = normalized(member.name)
                if drop(name):
                    removed += 1
                    removed_bytes += max(member.size, 0)
                    continue
                if member.isfile():
                    stream = src.extractfile(member)
                    if stream is None:
                        print("unreadable member: %s" % member.name, file=sys.stderr)
                        return 1
                    with stream:
                        dst.addfile(member, stream)
                else:
                    dst.addfile(member)
    print(
        "slim-rootfs-stream: dropped %d/%d entries (%d uncompressed bytes)"
        % (removed, total, removed_bytes),
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())