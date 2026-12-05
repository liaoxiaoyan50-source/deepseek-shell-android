#!/usr/bin/env python3
"""Verify the existing direct-AssetManager rootfs verification/extraction flow."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: test-runtime-installer-streaming.py <RuntimeInstaller.kt>")

source = Path(sys.argv[1]).read_text(encoding="utf-8")
verify_at = source.find("RuntimeArchiveVerifier.matches(input, expectedHash)")
extract_at = source.find("extractTarGz(input, tempRoot)")
checks = [
    ("verifies the APK asset stream before extraction", verify_at >= 0 and extract_at > verify_at),
    ("extracts directly from AssetManager", "context.assets.open(ARCHIVE_ASSET).use { input ->" in source),
    ("does not make a 500 MB cache copy", "File(context.cacheDir, \"debian-arm64.tar.gz\")" not in source),
    ("extractor accepts an input stream", "private fun extractTarGz(archive: InputStream, destination: File)" in source),
    ("reports insufficient storage during extraction", "isNoSpaceLeft()" in source),
]
failed = False
for label, passed in checks:
    print(f'{"PASS" if passed else "FAIL"}: {label}')
    failed |= not passed
if failed:
    raise SystemExit(1)
print("PASS: rootfs verification and extraction stream directly from APK assets")
