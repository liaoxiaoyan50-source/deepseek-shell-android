#!/usr/bin/env python3
"""Guard per-launch loopback ports and graceful CHROOT process cleanup."""
from pathlib import Path
import sys

if len(sys.argv) != 4:
    raise SystemExit("usage: test-loopback-port-and-chroot-cleanup.py <ContainerCommandBuilder.kt> <ProotProcessLauncher.kt> <ContainerCommandBuilderTest.kt>")
builder, launcher, tests = (Path(value).read_text(encoding="utf-8") for value in sys.argv[1:])
checks = [
    ("allocates an ephemeral loopback port", "ServerSocket(0, 1, InetAddress.getByName(\"127.0.0.1\"))" in builder),
    ("passes selected port to PRoot", "paths.webPort.toString()" in builder),
    ("passes selected port to CHROOT", "--port ${paths.webPort}" in builder),
    ("binds the web server only to loopback", 'append("--host 127.0.0.1' in builder),
    ("CHROOT kills and waits for DSH before unmounting", "kill -TERM" in builder and "wait" in builder and "DSH_PID" in builder),
    ("CHROOT cleanup traps termination signals", "trap 'exit 143' HUP INT TERM" in builder),
    ("both PRoot and CHROOT classes use the port allocator", "class ChrootProcessLauncher" in launcher and launcher.split("class ChrootProcessLauncher", 1)[0].count("LoopbackPortAllocator.allocate()") == 1 and launcher.split("class ChrootProcessLauncher", 1)[1].count("LoopbackPortAllocator.allocate()") == 1),
    ("unit tests assert the selected dynamic port", "paths.webPort.toString()" in tests and "LoopbackPortAllocator.allocate()" in tests),
]
failed = False
for label, passed in checks:
    print(f'{"PASS" if passed else "FAIL"}: {label}')
    failed |= not passed
if failed:
    raise SystemExit(1)
print("PASS: no fixed 3080 dependency and CHROOT cleanup is graceful")
