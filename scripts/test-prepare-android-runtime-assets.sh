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

original_archive_sha="$(sha256sum "$WORK/assets/runtime/debian-arm64.tar.gz" | cut -d ' ' -f 1)"
bash "$SCRIPT_DIR/prepare-android-runtime-assets.sh" "$WORK/RuntimeInstaller.kt" "$WORK/assets"

test -s "$WORK/assets/runtime/debian-arm64.tar.gzip"
test ! -e "$WORK/assets/runtime/debian-arm64.tar.gz"
gzip -t "$WORK/assets/runtime/debian-arm64.tar.gzip"
test "$(gzip -dc "$WORK/assets/runtime/debian-arm64.tar.gzip")" = 'debian-rootfs-test-payload'
final_archive_sha="$(sha256sum "$WORK/assets/runtime/debian-arm64.tar.gzip" | cut -d ' ' -f 1)"
test "$final_archive_sha" = "$original_archive_sha"
grep -Fxq '    private const val ARCHIVE_ASSET = "runtime/debian-arm64.tar.gzip"' "$WORK/RuntimeInstaller.kt"
! grep -Fq 'runtime/debian-arm64.tar.gz"' "$WORK/RuntimeInstaller.kt"
grep -Fxq '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef' "$WORK/assets/runtime/debian-arm64.sha256"

printf 'Android runtime asset naming and byte-preservation tests passed.\n'
