#!/usr/bin/env python3
"""Verify the Android PRoot executable and loaders before APK packaging."""
from __future__ import annotations

import pathlib
import re
import struct
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "app/src/main/jniLibs/arm64-v8a")
# The 32-bit loader is optional: ProotProcessLauncher only sets PROOT_LOADER_32 when
# the file is present, and a 64-bit-only payload runs 64-bit guest binaries fine.
REQUIRED = {
    "libproot.so": ("ELF64", "AArch64"),
    "libprootloader.so": ("ELF64", "AArch64"),
}
OPTIONAL = {
    "libprootloader32.so": ("ELF32", "ARM"),
}
MIN_LOAD_ALIGNMENT = 16 * 1024
EXPECTED_PROOT_VERSION = "5.1.107.105"


def fail(message: str) -> None:
    raise SystemExit(f"PRoot ELF verification failed: {message}")


def parse_elf(path: pathlib.Path) -> dict:
    data = path.read_bytes()
    if len(data) < 64 or data[:4] != b"\x7fELF":
        fail(f"{path.name}: not an ELF file")
    elf_class = data[4]
    endian = "<" if data[5] == 1 else ">"
    if elf_class == 2:
        machine = struct.unpack_from(endian + "H", data, 18)[0]
        phoff = struct.unpack_from(endian + "Q", data, 32)[0]
        phentsize = struct.unpack_from(endian + "H", data, 54)[0]
        phnum = struct.unpack_from(endian + "H", data, 56)[0]
        ph_fmt = endian + "IIQQQQQQ"
        align_offset = 48
        class_name = "ELF64"
        machine_name = {183: "AArch64"}.get(machine, str(machine))
    elif elf_class == 1:
        machine = struct.unpack_from(endian + "H", data, 18)[0]
        phoff = struct.unpack_from(endian + "I", data, 28)[0]
        phentsize = struct.unpack_from(endian + "H", data, 42)[0]
        phnum = struct.unpack_from(endian + "H", data, 44)[0]
        ph_fmt = endian + "IIIIIIII"
        align_offset = 28
        class_name = "ELF32"
        machine_name = {40: "ARM"}.get(machine, str(machine))
    else:
        fail(f"{path.name}: unsupported ELF class {elf_class}")

    load_alignments = []
    for index in range(phnum):
        offset = phoff + index * phentsize
        if offset + phentsize > len(data):
            fail(f"{path.name}: truncated program header table")
        fields = struct.unpack_from(ph_fmt, data, offset)
        if fields[0] == 1:
            load_alignments.append(fields[-1])
    return {"class": class_name, "machine": machine_name, "loads": load_alignments}


for filename, (expected_class, expected_machine) in {**REQUIRED, **{
    k: v for k, v in OPTIONAL.items() if (ROOT / k).is_file()
}}.items():
    path = ROOT / filename
    if not path.is_file() or path.stat().st_size == 0:
        fail(f"missing or empty artifact: {path}")

    elf = parse_elf(path)
    elf_class = elf["class"]
    machine = elf["machine"]
    if elf_class != expected_class:
        fail(f"{filename}: expected {expected_class}, got {elf_class or 'unknown'}")
    if machine != expected_machine:
        fail(f"{filename}: expected machine {expected_machine}, got {machine or 'unknown'}")

    load_alignments = elf["loads"]

    if not load_alignments:
        fail(f"{filename}: no PT_LOAD program headers found")
    too_small = [value for value in load_alignments if value < MIN_LOAD_ALIGNMENT]
    if too_small:
        rendered = ", ".join(hex(value) for value in load_alignments)
        fail(f"{filename}: PT_LOAD alignment below 16KB; found [{rendered}]")

    print(f"Verified {filename}: {elf_class}, {machine}, "
          f"PT_LOAD alignments {[hex(value) for value in load_alignments]}")

proot = ROOT / "libproot.so"
proot_bytes = proot.read_bytes()
version = re.search(rb"5\.1\.\d+\.\d+", proot_bytes)
if not version or version.group(0).decode("ascii") != EXPECTED_PROOT_VERSION:
    found = version.group(0).decode("ascii") if version else "missing"
    fail(f"libproot.so version mismatch: expected {EXPECTED_PROOT_VERSION}, got {found}")
if b"libtalloc.so.2" not in proot_bytes:
    fail("libproot.so does not reference libtalloc.so.2; update ProotProcessLauncher compatibility")
# AGP only packages *.so; the launcher copies libtalloc.so to cacheDir/proot-libs/libtalloc.so.2.
talloc = ROOT / "libtalloc.so"
if not talloc.is_file() or talloc.stat().st_size == 0:
    fail(f"missing or empty artifact: {talloc}")
if (ROOT / "libtalloc.so.2").exists():
    fail("libtalloc.so.2 must not be committed to jniLibs: AGP ignores it; ship libtalloc.so only")
print(f"Verified libproot.so version string: {EXPECTED_PROOT_VERSION} and libtalloc.so.2 dependency.")
print("Verified libtalloc.so is shipped for the runtime cacheDir copy (no .so.2 in jniLibs).")
print("All Android PRoot ELF artifacts passed architecture, 16KB alignment, and version checks.")
