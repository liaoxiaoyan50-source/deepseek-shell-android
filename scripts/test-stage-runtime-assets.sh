#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

SOURCE="$WORK/source"
GENERATED_ROOT="$WORK/generated"
GENERATED="$GENERATED_ROOT/runtime"
mkdir -p "$SOURCE" "$GENERATED"

printf 'debian-rootfs-test-payload' > "$WORK/rootfs.real"
printf '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef  debian-arm64.tar.gz\n' > "$WORK/hash.real"
ln -s "$WORK/rootfs.real" "$SOURCE/debian-arm64.tar.gz"
ln -s "$WORK/hash.real" "$SOURCE/debian-arm64.sha256"

"$SCRIPT_DIR/stage-runtime-assets.sh" "$SOURCE" "$GENERATED_ROOT"

for name in debian-arm64.tar.gz debian-arm64.sha256; do
  test -s "$GENERATED/$name"
  test ! -L "$GENERATED/$name"
  cmp "$SOURCE/$name" "$GENERATED/$name"
done

printf 'Runtime asset staging tests passed.\n'
