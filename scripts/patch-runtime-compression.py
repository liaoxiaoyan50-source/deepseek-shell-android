#!/usr/bin/env python3
"""Use maximum gzip compression for the bundled Debian runtime archive."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-runtime-compression.py <build-runtime.sh>")
path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")
old = "docker export \"$CONTAINER\" | gzip -1 -n > \"$TMP_ARCHIVE\""
new = "docker export \"$CONTAINER\" | gzip -9 -n > \"$TMP_ARCHIVE\""
if source.count(old) != 1:
    raise SystemExit(f"Expected one gzip -1 archive pipeline, found {source.count(old)}")
path.write_text(source.replace(old, new, 1), encoding="utf-8")
print(f"Enabled maximum deterministic gzip compression in {path}")
