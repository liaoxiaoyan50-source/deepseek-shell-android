#!/usr/bin/env python3
"""Use filesystem hard links for tar hard-link entries, falling back safely to copies."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-runtime-installer-streaming.py <RuntimeInstaller.kt>")

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
old = "                Files.copy(sourcePath, destinationPath)\n"
new = (
    "                runCatching { Files.createLink(destinationPath, sourcePath) }\n"
    "                    .getOrElse { Files.copy(sourcePath, destinationPath) }\n"
)
if source.count(old) != 1:
    raise SystemExit(f"Expected one hard-link copy site, found {source.count(old)}")
source = source.replace(old, new, 1)
path.write_text(source, encoding="utf-8")
print(f"Patched tar hard-link materialization in {path}")
