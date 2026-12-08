#!/usr/bin/env bash
# Make an x86_64 `aapt2` usable on an aarch64 Linux host.
#
# Google publishes `com.android.tools.build:aapt2` only for linux (x86_64), osx and
# windows. On an aarch64 host the AGP resource tasks therefore fail with
# "Syntax error: word unexpected" / "Exec format error". Running the x86_64 binary
# under qemu user emulation is enough for the resource compiler, which is not
# performance critical at this project size.
#
# Usage:
#   scripts/setup-aapt2-qemu.sh <path-to-x86_64-aapt2> [output-dir]
#
# Then add to gradle.properties:
#   android.aapt2FromMavenOverride=<output-dir>/aapt2
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <path-to-x86_64-aapt2> [output-dir]" >&2
  exit 64
fi

REAL_AAPT2="$1"
OUT_DIR="${2:-$HOME/.cache/dsh-aapt2-qemu}"

[[ -f "$REAL_AAPT2" ]] || { echo "aapt2 binary not found: $REAL_AAPT2" >&2; exit 1; }

QEMU=""
for candidate in qemu-x86_64-static qemu-x86_64; do
  if command -v "$candidate" >/dev/null 2>&1; then QEMU="$(command -v "$candidate")"; break; fi
done
[[ -n "$QEMU" ]] || {
  echo "qemu-x86_64 not found. Install it with: apt-get install -y qemu-user-static" >&2
  exit 1
}

# The emulated binary needs the x86_64 loaders even on an arm64 host.
for loader in /lib64/ld-linux-x86-64.so.2 /lib/x86_64-linux-gnu/ld-linux-x86-64.so.2; do
  [[ -e "$loader" ]] && HAVE_LOADER=1 && break
done
[[ "${HAVE_LOADER:-0}" = 1 ]] || {
  echo "x86_64 loader missing. Install it with:" >&2
  echo "  dpkg --add-architecture amd64" >&2
  echo "  apt-get install -y libc6:amd64 libstdc++6:amd64 zlib1g:amd64" >&2
  exit 1
}

mkdir -p "$OUT_DIR"
install -m 0755 "$REAL_AAPT2" "$OUT_DIR/aapt2.real"

cat > "$OUT_DIR/aapt2" <<EOF
#!/bin/sh
exec "$QEMU" "$OUT_DIR/aapt2.real" "\$@"
EOF
chmod 0755 "$OUT_DIR/aapt2"

# Fail loudly here rather than mid-build.
if ! "$OUT_DIR/aapt2" version > /dev/null 2>&1; then
  echo "Wrapped aapt2 failed its version check; qemu emulation is not working." >&2
  exit 1
fi
"$OUT_DIR/aapt2" version

echo
echo "Wrapped aapt2 ready: $OUT_DIR/aapt2"
echo "Add this line to gradle.properties:"
echo "  android.aapt2FromMavenOverride=$OUT_DIR/aapt2"
