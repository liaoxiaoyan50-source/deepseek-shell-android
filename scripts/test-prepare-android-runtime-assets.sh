#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/assets/runtime"

printf 'debian-rootfs-test-payload\n' | gzip -n > "$WORK/assets/runtime/debian-arm64.tar.gz"
printf '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef\n' > "$WORK/assets/runtime/debian-arm64.sha256"
cat > "$WORK/RuntimeInstaller.kt" <<'KOTLIN'
object RuntimeInstaller {
    private const val ARCHIVE_ASSET = "runtime/debian-arm64.tar.gz"
}
KOTLIN

bash "$SCRIPT_DIR/prepare-android-runtime-assets.sh" "$WORK/RuntimeInstaller.kt" "$WORK/assets"

test -s "$WORK/assets/runtime/debian-arm64.tar.gzip"
test ! -e "$WORK/assets/runtime/debian-arm64.tar.gz"
gzip -t "$WORK/assets/runtime/debian-arm64.tar.gzip"
test "$(gzip -dc "$WORK/assets/runtime/debian-arm64.tar.gzip")" = 'debian-rootfs-test-payload'
grep -Fq 'runtime/debian-arm64.tar.gzip' "$WORK/RuntimeInstaller.kt"
! grep -Fq 'runtime/debian-arm64.tar.gz"' "$WORK/RuntimeInstaller.kt"
grep -Fxq '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef' "$WORK/assets/runtime/debian-arm64.sha256"

# Idempotency: running the preparer again on an already-prepared tree must be a no-op.
# The previous implementation matched the "debian-arm64.tar.gz" prefix inside the already
# rewritten ".tar.gzip" value and produced ".gzipip", which made the APK unable to open its
# own rootfs asset on first launch.
source_before="$(cat "$WORK/RuntimeInstaller.kt")"
bash "$SCRIPT_DIR/prepare-android-runtime-assets.sh" "$WORK/RuntimeInstaller.kt" "$WORK/assets"
test "$(cat "$WORK/RuntimeInstaller.kt")" = "$source_before"
grep -Fq 'runtime/debian-arm64.tar.gzip"' "$WORK/RuntimeInstaller.kt"
! grep -Fq 'gzipip' "$WORK/RuntimeInstaller.kt"
test -s "$WORK/assets/runtime/debian-arm64.tar.gzip"

# A corrupted constant must be rejected, not silently normalized.
mkdir -p "$WORK/corrupt/assets/runtime"
printf 'payload\n' | gzip -n > "$WORK/corrupt/assets/runtime/debian-arm64.tar.gzip"
cp "$WORK/assets/runtime/debian-arm64.sha256" "$WORK/corrupt/assets/runtime/debian-arm64.sha256"
cat > "$WORK/corrupt/RuntimeInstaller.kt" <<'KOTLIN'
object RuntimeInstaller {
    private const val ARCHIVE_ASSET = "runtime/debian-arm64.tar.gzipip"
}
KOTLIN
if bash "$SCRIPT_DIR/prepare-android-runtime-assets.sh" \
    "$WORK/corrupt/RuntimeInstaller.kt" "$WORK/corrupt/assets" >/dev/null 2>&1; then
  echo "Preparer accepted a corrupted '.gzipip' asset constant" >&2
  exit 1
fi
grep -Fq 'gzipip' "$WORK/corrupt/RuntimeInstaller.kt"

printf 'Android runtime asset naming tests passed.\n'
