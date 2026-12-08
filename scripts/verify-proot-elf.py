#!/usr/bin/env python3
"""Verify the Android PRoot executable and loaders before APK packaging."""
from __future__ import annotations

import pathlib
import subprocess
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


def output(*args: str) -> str:
    return subprocess.check_output(args, text=True, stderr=subprocess.STDOUT)


def fail(message: str) -> None:
    raise SystemExit(f"PRoot ELF verification failed: {message}")


for filename, (expected_class, expected_machine) in {**REQUIRED, **{
    k: v for k, v in OPTIONAL.items() if (ROOT / k).is_file()
}}.items():
    path = ROOT / filename
    if not path.is_file() or path.stat().st_size == 0:
        fail(f"missing or empty artifact: {path}")

    header = output("readelf", "-h", str(path))
    elf_class = next((line.split(":", 1)[1].strip() for line in header.splitlines()
                      if line.strip().startswith("Class:")), "")
    machine = next((line.split(":", 1)[1].strip() for line in header.splitlines()
                    if line.strip().startswith("Machine:")), "")
    if elf_class != expected_class:
        fail(f"{filename}: expected {expected_class}, got {elf_class or 'unknown'}")
    if machine != expected_machine:
        fail(f"{filename}: expected machine {expected_machine}, got {machine or 'unknown'}")

    program_headers = output("readelf", "-lW", str(path))
    load_alignments = []
    for line in program_headers.splitlines():
        fields = line.split()
        if fields and fields[0] == "LOAD":
            try:
                load_alignments.append(int(fields[-1], 0))
            except ValueError:
                fail(f"{filename}: cannot parse PT_LOAD alignment from: {line}")

    if not load_alignments:
        fail(f"{filename}: no PT_LOAD program headers found")
    too_small = [value for value in load_alignments if value < MIN_LOAD_ALIGNMENT]
    if too_small:
        rendered = ", ".join(hex(value) for value in load_alignments)
        fail(f"{filename}: PT_LOAD alignment below 16KB; found [{rendered}]")

    print(f"Verified {filename}: {elf_class}, {machine}, "
          f"PT_LOAD alignments {[hex(value) for value in load_alignments]}")

print("All Android PRoot ELF artifacts passed architecture and 16KB alignment checks.")
