#!/usr/bin/env bash
# Strip build-time-only content from a staged Debian rootfs before it is packed.
#
# The rootfs is produced by debootstrap + npm, which leaves package caches, manuals and
# Apache-licensed docs that nothing reads at runtime. Removing them dropped the packaged
# APK from 541 MB to 376 MB (rootfs tarball 565 MB -> 392 MB) with no functional change:
# `dsh --profile web` still reaches HTTP 401 (its "ready, needs auth" state) afterwards.
#
# Usage: scripts/slim-rootfs.sh <rootfs-dir>
set -euo pipefail

if [[ $# -ne 1 ]]; then
  echo "Usage: $0 <rootfs-dir>" >&2
  exit 64
fi

ROOTFS="$1"
[[ -d "$ROOTFS" ]] || { echo "rootfs directory not found: $ROOTFS" >&2; exit 1; }

# Refuse to touch anything that is not a plausible Debian rootfs.
for required in usr/bin/node usr/bin/dsh bin/sh etc/passwd; do
  [[ -e "$ROOTFS/$required" ]] || {
    echo "Refusing to slim: $ROOTFS does not look like a prepared rootfs (missing $required)" >&2
    exit 1
  }
done

before="$(du -sm "$ROOTFS" | cut -f1)"

# Package caches and logs: pure build residue.
rm -rf "$ROOTFS"/var/cache/apt/* \
       "$ROOTFS"/var/cache/debconf/* \
       "$ROOTFS"/var/lib/apt/lists/* \
       "$ROOTFS"/var/log/* \
       "$ROOTFS"/root/.npm \
       "$ROOTFS"/tmp/* 2>/dev/null || true

# Documentation and man pages. Nothing in the runtime reads these, and Debian package
# copyright notices are still shipped in the APK's own THIRD_PARTY_NOTICES.
rm -rf "$ROOTFS"/usr/share/doc/* \
       "$ROOTFS"/usr/share/man/* \
       "$ROOTFS"/usr/share/info/* 2>/dev/null || true

# npm ships TypeScript sources, declaration files, source maps and READMEs next to the
# compiled JavaScript. Node only ever loads the .js, so these are dead weight: 25,608 .ts
# sources alone account for 278 MiB. Removing them took the unpacked rootfs from
# 1747 MiB to 1144 MiB with `dsh --profile web` still reaching HTTP 401.
NM_DIR="$ROOTFS/usr/lib/node_modules"
if [[ -d "$NM_DIR" ]]; then
  find "$NM_DIR" -name '*.ts' -type f -delete 2>/dev/null || true
  find "$NM_DIR" -name '*.map' -type f -delete 2>/dev/null || true
  find "$NM_DIR" \( -name '*.d.ts' -o -name '*.d.mts' -o -name '*.d.cts' \) -type f -delete 2>/dev/null || true
  find "$NM_DIR" -name '*.md' -type f -delete 2>/dev/null || true
fi

# Keep the guest resolvable even before the installer rewrites it from ConnectivityManager.
mkdir -p "$ROOTFS/etc"
cat > "$ROOTFS/etc/resolv.conf" <<'RESOLV'
nameserver 8.8.8.8
nameserver 1.1.1.1
options edns0
RESOLV

# `dsh plugin` forwards to pnpm, which is not part of the base image. Enable it through
# the bundled corepack so plugin management works at runtime.
#
# corepack only creates a shim; the actual pnpm binary is fetched on first use and cached
# under /root/.cache, which lives inside the rootfs (only /root/.dsh is bind-mounted).
# Resolving it here means the APK ships with a working pnpm instead of downloading ~50 MiB
# on the user's first `dsh plugin` call, which would fail outright when offline.
if [[ -x "$ROOTFS/usr/bin/corepack" ]]; then
  COREPACK_ENABLE_DOWNLOAD_PROMPT=0 chroot "$ROOTFS" /usr/bin/env -i \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    HOME=/root TMPDIR=/tmp COREPACK_ENABLE_DOWNLOAD_PROMPT=0 \
    corepack enable pnpm >/dev/null 2>&1 || \
    echo "warning: could not enable pnpm; 'dsh plugin' will not work" >&2

  # Prime the cache so the first offline `dsh plugin` invocation succeeds.
  COREPACK_ENABLE_DOWNLOAD_PROMPT=0 chroot "$ROOTFS" /usr/bin/env -i \
    PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    HOME=/root TMPDIR=/tmp COREPACK_ENABLE_DOWNLOAD_PROMPT=0 \
    pnpm --version >/dev/null 2>&1 || \
    echo "warning: pnpm cache was not primed; first 'dsh plugin' call needs network" >&2

  # Verify it resolves without network, which is the property that matters in the APK.
  if COREPACK_ENABLE_NETWORK=0 COREPACK_ENABLE_DOWNLOAD_PROMPT=0 chroot "$ROOTFS" \
      /usr/bin/env -i PATH=/usr/bin:/bin HOME=/root TMPDIR=/tmp \
      COREPACK_ENABLE_NETWORK=0 COREPACK_ENABLE_DOWNLOAD_PROMPT=0 \
      pnpm --version >/dev/null 2>&1; then
    echo "pnpm baked into the rootfs and resolves offline"
  else
    echo "warning: pnpm does not resolve offline; 'dsh plugin' will need network" >&2
  fi
fi

after="$(du -sm "$ROOTFS" | cut -f1)"

# Fail loudly if the essentials disappeared rather than shipping a broken rootfs.
for required in usr/bin/node usr/bin/dsh bin/sh etc/passwd etc/resolv.conf; do
  [[ -e "$ROOTFS/$required" ]] || {
    echo "Slimming removed a required file: $required" >&2
    exit 1
  }
done

echo "Rootfs slimmed: ${before} MiB -> ${after} MiB (saved $((before - after)) MiB)"
