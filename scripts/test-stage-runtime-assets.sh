#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

# Reproduce the important case: generated files are symlinks already inside
# the default Android assets directory. Staging must replace links with bytes.
ASSETS_ROOT="$WORK/app/src/main/assets"
SOURCE_DIR="$ASSETS_ROOT/runtime"
mkdir -p "$SOURCE_DIR"
printf 'actual-rootfs-test-payload' > "$WORK/rootfs.real"
printf '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef\n' > "$WORK/hash.real"
ln -s "$WORK/rootfs.real" "$SOURCE_DIR/debian-arm64.tar.gz"
ln -s "$WORK/hash.real" "$SOURCE_DIR/debian-arm64.sha256"

"$SCRIPT_DIR/stage-runtime-assets.sh" "$SOURCE_DIR" "$ASSETS_ROOT"

for name in debian-arm64.tar.gz debian-arm64.sha256; do
  test -s "$SOURCE_DIR/$name"
  test ! -L "$SOURCE_DIR/$name"
done
cmp "$SOURCE_DIR/debian-arm64.tar.gz" "$WORK/rootfs.real"
cmp "$SOURCE_DIR/debian-arm64.sha256" "$WORK/hash.real"

printf 'In-place runtime asset staging tests passed.\n'
