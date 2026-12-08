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
[[ -s "$HASH_ASSET" ]] || { echo "Generated Debian SHA-256 missing: $HASH_ASSET" >&2; exit 1; }

# Assets: accept either the freshly generated .tar.gz or an already-prepared .tar.gzip.
# Refusing the second state made this script non-idempotent, so re-running it (or running
# it on a source archive that already points at .tar.gzip) failed or, worse, rewrote the
# constant to ".gzipip". Both inputs are valid; only "neither" and "both" are errors.
if [[ -e "$GZIP_ASSET" && -e "$ANDROID_ASSET" ]]; then
  echo "Both $GZIP_ASSET and $ANDROID_ASSET exist; refusing to guess which one wins" >&2
  exit 1
fi
if [[ ! -e "$GZIP_ASSET" && ! -e "$ANDROID_ASSET" ]]; then
  echo "Generated Debian rootfs missing: neither $GZIP_ASSET nor $ANDROID_ASSET exists" >&2
  exit 1
fi
if [[ -e "$GZIP_ASSET" ]]; then
  [[ -s "$GZIP_ASSET" ]] || { echo "Generated Debian rootfs is empty: $GZIP_ASSET" >&2; exit 1; }
  gzip -t "$GZIP_ASSET"
fi

KOTLIN_TMP="$(mktemp "${KOTLIN_FILE}.XXXXXX")"
trap 'rm -f -- "$KOTLIN_TMP"' EXIT
python3 - "$KOTLIN_FILE" "$KOTLIN_TMP" <<'PY'
from pathlib import Path
import re
import sys

source = Path(sys.argv[1]).read_text(encoding="utf-8")
target = "runtime/debian-arm64.tar.gzip"

# A ".gzipip" constant is the signature of the old non-idempotent script: it matched the
# "debian-arm64.tar.gz" prefix inside an already-normalized ".tar.gzip" value. Such a source
# can never open its packaged asset, so fail instead of silently normalizing it away.
if "gzipip" in source:
    raise SystemExit(
        "RuntimeInstaller contains a corrupted asset name ('gzipip'); fix the constant to "
        f"{target!r} before running this script"
    )

pattern = re.compile(r'(?P<prefix>ARCHIVE_ASSET\s*=\s*")(?P<value>[^"]*)(?P<suffix>")')
matches = list(pattern.finditer(source))
if len(matches) != 1:
    raise SystemExit(
        f"Expected exactly one ARCHIVE_ASSET constant in RuntimeInstaller; found {len(matches)}"
    )

value = matches[0].group("value")
accepted = {"runtime/debian-arm64.tar.gz", target}
if value not in accepted:
    raise SystemExit(
        f"Unexpected ARCHIVE_ASSET value {value!r}; expected one of {sorted(accepted)}"
    )

Path(sys.argv[2]).write_text(
    source[: matches[0].start("value")] + target + source[matches[0].end("value") :],
    encoding="utf-8",
)
PY

# Android's AssetManager treats a trailing .gz as a compression marker and
# exposes the asset without that suffix. .tar.gzip does not end in .gz, so
# the APK entry name remains stable while its bytes stay gzip-compressed.
if [[ -e "$GZIP_ASSET" ]]; then
  mv -- "$GZIP_ASSET" "$ANDROID_ASSET"
fi
mv -- "$KOTLIN_TMP" "$KOTLIN_FILE"
trap - EXIT

test -s "$ANDROID_ASSET"
test ! -e "$GZIP_ASSET"
gzip -t "$ANDROID_ASSET"
grep -Fq '"runtime/debian-arm64.tar.gzip"' "$KOTLIN_FILE"
printf 'Android runtime asset prepared: %s (%s bytes)\n' "$ANDROID_ASSET" "$(stat -c '%s' "$ANDROID_ASSET")"
