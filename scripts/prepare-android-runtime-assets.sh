#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 <RuntimeInstaller.kt> <generated-assets-root>" >&2
  exit 64
fi

KOTLIN_FILE="$1"
ASSETS_ROOT="$2"
RUNTIME_DIR="$ASSETS_ROOT/runtime"
GZIP_ASSET="$RUNTIME_DIR/debian-arm64.tar.gz"
ANDROID_ASSET="$RUNTIME_DIR/debian-arm64.tar.gzip"
HASH_ASSET="$RUNTIME_DIR/debian-arm64.sha256"

[[ -s "$KOTLIN_FILE" ]] || { echo "RuntimeInstaller source missing: $KOTLIN_FILE" >&2; exit 1; }
[[ -s "$GZIP_ASSET" ]] || { echo "Generated Debian rootfs missing: $GZIP_ASSET" >&2; exit 1; }
[[ -s "$HASH_ASSET" ]] || { echo "Generated Debian SHA-256 missing: $HASH_ASSET" >&2; exit 1; }
[[ ! -e "$ANDROID_ASSET" ]] || { echo "Refusing to overwrite existing Android asset: $ANDROID_ASSET" >&2; exit 1; }

gzip -t "$GZIP_ASSET"
KOTLIN_TMP="$(mktemp "${KOTLIN_FILE}.XXXXXX")"
trap 'rm -f -- "$KOTLIN_TMP"' EXIT
python3 - "$KOTLIN_FILE" "$KOTLIN_TMP" <<'PY'
from pathlib import Path
import sys

source = Path(sys.argv[1]).read_text(encoding="utf-8")
needle = "debian-arm64.tar.gz"
count = source.count(needle)
if count != 1:
    raise SystemExit(
        f"Expected exactly one RuntimeInstaller asset reference to {needle!r}; found {count}"
    )
Path(sys.argv[2]).write_text(source.replace(needle, "debian-arm64.tar.gzip"), encoding="utf-8")
PY

# Android's AssetManager treats a trailing .gz as a compression marker and
# exposes the asset without that suffix. .tgz preserves the exact APK name while
# retaining the same gzip-compressed bytes for GzipCompressorInputStream.
mv -- "$GZIP_ASSET" "$ANDROID_ASSET"
mv -- "$KOTLIN_TMP" "$KOTLIN_FILE"
trap - EXIT

test -s "$ANDROID_ASSET"
test ! -e "$GZIP_ASSET"
gzip -t "$ANDROID_ASSET"
printf 'Android runtime asset prepared: %s (%s bytes)\n' "$ANDROID_ASSET" "$(stat -c '%s' "$ANDROID_ASSET")"
