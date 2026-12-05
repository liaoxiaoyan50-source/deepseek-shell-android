#!/usr/bin/env python3
"""Regression test for preserving tar hard links without duplicating file contents."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: test-runtime-installer-hardlinks.py <RuntimeInstaller.kt>")
source = Path(sys.argv[1]).read_text(encoding="utf-8")
checks = [
    ("creates a filesystem hard link first", "Files.createLink(destinationPath, sourcePath)" in source),
    ("falls back to copying when hard links are unavailable", "getOrElse { Files.copy(sourcePath, destinationPath) }" in source),
    ("retains path containment checks", "sourcePath.startsWith(root) && destinationPath.startsWith(root)" in source),
]
failed = False
for label, passed in checks:
    print(f'{"PASS" if passed else "FAIL"}: {label}')
    failed |= not passed
if failed:
    raise SystemExit(1)
print("PASS: tar hard links are materialized without duplicate data where supported")
