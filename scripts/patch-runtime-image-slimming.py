#!/usr/bin/env python3
"""Remove the native-addon build toolchain after DSH has been installed and smoke-tested."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-runtime-image-slimming.py <Dockerfile>")

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
needle = "    && apt-get clean \\\n"
replacement = (
    "    && apt-get purge -y --auto-remove g++ make pkg-config gnupg \\\n"
    "    && apt-get clean \\\n"
)
if source.count(needle) != 1:
    raise SystemExit(f"Expected one apt-get clean step, found {source.count(needle)}")
source = source.replace(needle, replacement, 1)
path.write_text(source, encoding="utf-8")
print(f"Removed build-only compiler packages from {path}")
