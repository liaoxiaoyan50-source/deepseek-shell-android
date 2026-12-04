#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 2 ]]; then
  echo "Usage: $0 <source-runtime-asset-dir> <generated-assets-root>" >&2
  exit 64
fi

SOURCE_DIR="$1"
GENERATED_ASSETS_ROOT="$2"

for name in debian-arm64.tar.gz debian-arm64.sha256; do
  source_file="$SOURCE_DIR/$name"
  destination_file="$GENERATED_ASSETS_ROOT/runtime/$name"

  if [[ ! -s "$source_file" ]]; then
    echo "Required runtime asset is missing or empty: $source_file" >&2
    exit 1
  fi

  # install copies file contents (dereferencing symlinks) into a dedicated
  # Gradle asset source directory, yielding ordinary files rather than links.
  install -D -m 0644 -- "$source_file" "$destination_file"

  if [[ ! -s "$destination_file" || -L "$destination_file" ]]; then
    echo "Runtime asset was not materialized as a regular file: $destination_file" >&2
    exit 1
  fi
done
