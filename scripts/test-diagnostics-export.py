#!/usr/bin/env python3
"""Verify users can export a bounded, credential-redacted DSH startup log."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: test-diagnostics-export.py <MainActivity.kt>")
source = Path(sys.argv[1]).read_text(encoding="utf-8")
checks = [
    ("adds a diagnostic export button", 'text = "导出启动诊断"' in source),
    ("finds DSH logs in the mapped private home", 'File(filesDir, "dsh-home/logs")' in source),
    ("uses Android's document picker", "Intent.ACTION_CREATE_DOCUMENT" in source and "Intent.CATEGORY_OPENABLE" in source),
    ("copies the latest log to the selected URI", "contentResolver.openOutputStream(uri)" in source and "log.bufferedReader" in source),
    ("redacts credential-bearing lines", "sanitizeDiagnosticLine" in source and "credentialPattern" in source),
    ("redacts URLs", 'URL 已脱敏' in source),
    ("caps exported log size", "MAX_DIAGNOSTICS_EXPORT_BYTES" in source),
    ("handles canceled and failed exports", "onActivityResult" in source and "导出诊断失败" in source),
]
failed = False
for label, passed in checks:
    print(f'{"PASS" if passed else "FAIL"}: {label}')
    failed |= not passed
if failed:
    raise SystemExit(1)
print("PASS: users can export bounded, redacted DSH startup diagnostics")
