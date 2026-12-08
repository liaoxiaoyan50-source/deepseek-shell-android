#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

# The entire runtime directory is a symlink into an external build/cache path.
ASSETS_ROOT="$WORK/app/src/main/assets"
REAL_RUNTIME="$WORK/generated-runtime"
mkdir -p "$ASSETS_ROOT" "$REAL_RUNTIME"
printf 'actual-rootfs-test-payload' > "$WORK/rootfs.real"
printf '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef\n' > "$WORK/hash.real"
ln -s "$WORK/rootfs.real" "$REAL_RUNTIME/debian-arm64.tar.gz"
ln -s "$WORK/hash.real" "$REAL_RUNTIME/debian-arm64.sha256"
ln -s "$REAL_RUNTIME" "$ASSETS_ROOT/runtime"

# Run through `bash` rather than executing directly: repacking this repository has
# already dropped the executable bit once, and a direct exec then fails with
# "Permission denied" instead of running the test.
bash "$SCRIPT_DIR/stage-runtime-assets.sh" "$ASSETS_ROOT/runtime" "$ASSETS_ROOT"

test -d "$ASSETS_ROOT/runtime"
test ! -L "$ASSETS_ROOT/runtime"
for name in debian-arm64.tar.gz debian-arm64.sha256; do
  test -s "$ASSETS_ROOT/runtime/$name"
  test ! -L "$ASSETS_ROOT/runtime/$name"
done
cmp "$ASSETS_ROOT/runtime/debian-arm64.tar.gz" "$WORK/rootfs.real"
cmp "$ASSETS_ROOT/runtime/debian-arm64.sha256" "$WORK/hash.real"
printf 'Symlinked runtime directory staging tests passed.\n'
