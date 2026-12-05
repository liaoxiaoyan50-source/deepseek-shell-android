#!/usr/bin/env python3
"""Regression checks for direct, hash-verified Android asset extraction."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: test-runtime-installer-streaming.py <RuntimeInstaller.kt>")

source = Path(sys.argv[1]).read_text(encoding="utf-8")
checks = [
    ("verifies the compressed asset SHA-256 before extraction", "verifyAssetSha256(expectedHash)" in source and "MessageDigest.getInstance(\"SHA-256\")" in source),
    ("extracts directly from AssetManager", "context.assets.open(ARCHIVE_ASSET).use { input ->" in source and "extractTarGz(input, tempRoot)" in source),
    ("does not make a 500 MB cache copy", "File(context.cacheDir, \"debian-arm64.tar.gz\")" not in source and "FileOutputStream(archive)" not in source),
    ("extractor accepts an input stream", "private fun extractTarGz(compressedInput: InputStream, destination: File)" in source),
    ("creates hard links rather than copying their full contents", "Files.createLink(destinationPath, sourcePath)" in source),
    ("retains a safe copy fallback for unsupported hard links", "Files.copy(sourcePath, destinationPath)" in source),
]
failed = False
for label, passed in checks:
    print(f'{"PASS" if passed else "FAIL"}: {label}')
    failed |= not passed
if failed:
    raise SystemExit(1)
print("PASS: rootfs extraction avoids the temporary compressed-archive copy")
