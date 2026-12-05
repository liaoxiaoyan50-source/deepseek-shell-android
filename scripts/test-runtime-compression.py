#!/usr/bin/env python3
"""Ensure runtime archive compression uses a size-efficient deterministic gzip level."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: test-runtime-compression.py <build-runtime.sh>")
source = Path(sys.argv[1]).read_text(encoding="utf-8")
checks = [
    ("uses gzip level 9", "gzip -9 -n" in source),
    ("keeps deterministic gzip metadata", "gzip -9 -n" in source),
    ("writes the same runtime archive path", "debian-arm64.tar.gz" in source),
    ("recomputes the sidecar after compression", "sha256sum \"$ASSET_DIR/debian-arm64.tar.gz\"" in source),
]
failed = False
for label, passed in checks:
    print(f'{"PASS" if passed else "FAIL"}: {label}')
    failed |= not passed
if failed:
    raise SystemExit(1)
print("PASS: rootfs compression is deterministic and size optimized")
