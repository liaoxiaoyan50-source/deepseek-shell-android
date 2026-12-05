#!/usr/bin/env python3
"""Guard against shipping build-only compiler tooling in the Debian runtime image."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: test-runtime-image-slimming.py <Dockerfile>")

source = Path(sys.argv[1]).read_text(encoding="utf-8")
purge = "apt-get purge -y --auto-remove g++ make pkg-config gnupg"
install = source.find("npm install --global")
smoke = source.find("dsh-smoke-home")
purge_at = source.find(purge)
clean_at = source.find("apt-get clean")
checks = [
    ("installs and builds DSH before removing build tools", install >= 0 and smoke > install and purge_at > smoke),
    ("purges compiler and package-signing tools from final rootfs", purge_at >= 0),
    ("purges tools before cleaning apt metadata", clean_at > purge_at),
    ("keeps runtime C++ libraries installed", "libstdc++6 libgcc-s1 libc6" in source),
]
failed = False
for label, passed in checks:
    print(f'{"PASS" if passed else "FAIL"}: {label}')
    failed |= not passed
if failed:
    raise SystemExit(1)
print("PASS: final Debian rootfs no longer retains build-only compiler toolchain")
