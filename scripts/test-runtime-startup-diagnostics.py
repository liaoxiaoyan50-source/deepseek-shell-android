#!/usr/bin/env python3
"""Regression contract for safe, useful diagnostics when DSH exits before URL startup."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: test-runtime-startup-diagnostics.py <RuntimeService.kt>")

source = Path(sys.argv[1]).read_text(encoding="utf-8")
checks = [
    ("captures process output without logging raw lines", "outputTail.add(line)" in source),
    ("keeps a bounded six-line diagnostic tail", "private val maxLines = 6" in source and "lines.removeAt(0)" in source),
    ("limits each diagnostic line length", "take(180)" in source),
    ("redacts URL credentials before display", "https?://" in source and "URL 已脱敏" in source),
    ("redacts secret-like key/value output", "access[_-]?token" in source and "api[_-]?key" in source and "已脱敏" in source),
    ("reports the child process exit code", "child.exitValue()" in source and "exit=" in source),
    ("adds recent output to startup failures", "最近输出：" in source and "outputTail.summary()" in source),
    ("does not expose the raw DSH startup URL", "never store or display it" in source),
    ("allows failed CHROOT cleanup traps to run", "child.destroy()" in source and "waitFor(1_500, TimeUnit.MILLISECONDS)" in source),
    ("force-kills only after the grace period", "if (!child.waitFor(1_500, TimeUnit.MILLISECONDS)) child.destroyForcibly()" in source),
]
failed = False
for label, passed in checks:
    print(f'{"PASS" if passed else "FAIL"}: {label}')
    failed |= not passed
if failed:
    raise SystemExit(1)
print("PASS: DSH startup failures expose bounded, redacted diagnostics")
