#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 <source-runtime-asset-dir> <android-assets-root>" >&2
  exit 64
fi

SOURCE_DIR="$1"
ASSETS_ROOT="$2"
DEST_DIR="$ASSETS_ROOT/runtime"
STAGING_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/deepseek-runtime-assets.XXXXXX")"
trap 'rm -rf "$STAGING_ROOT"' EXIT

# Materialize files outside the destination first. This safely handles the
# in-place case where generated assets are symlinks already under src/main/assets.
for name in debian-arm64.tar.gz debian-arm64.sha256; do
  source_file="$SOURCE_DIR/$name"
  staged_file="$STAGING_ROOT/runtime/$name"

  if [[ ! -s "$source_file" ]]; then
    echo "Required runtime asset is missing or empty: $source_file" >&2
    exit 1
  fi

  install -D -m 0644 -- "$source_file" "$staged_file"
  if [[ ! -s "$staged_file" || -L "$staged_file" ]]; then
    echo "Runtime asset was not materialized as a regular file: $staged_file" >&2
    exit 1
  fi
done

mkdir -p "$DEST_DIR"
for name in debian-arm64.tar.gz debian-arm64.sha256; do
  mv -f -- "$STAGING_ROOT/runtime/$name" "$DEST_DIR/$name"
  if [[ ! -s "$DEST_DIR/$name" || -L "$DEST_DIR/$name" ]]; then
    echo "Runtime asset was not installed as a regular file: $DEST_DIR/$name" >&2
    exit 1
  fi
done
