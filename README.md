# DeepSeek Shell Android

Kotlin-based Android shell project bundling Debian ARM64 userspace, Node.js 24, DeepSeek Harness (DSH), PRoot/chroot launch support, and an embedded Android WebView.

## Source archive

The source project is stored under `payload/` as ordered binary chunks. Reconstruct and extract it with:

```bash
cat payload/source.tar.xz.part* > DeepSeekShell-Android-project.tar.xz
mkdir -p deepseek-shell-android
tar -xJf DeepSeekShell-Android-project.tar.xz -C deepseek-shell-android
```

The archive **is** the final source. Every compatibility change, feature and regression fix
is committed to it; the workflow only asserts that the expected code is present before
building. It never rewrites sources.

This replaced an earlier scheme that stored a pre-change tree and applied ~22 Python scripts
inside CI that edited Kotlin files by exact string replacement. That approach broke whenever a
source line moved, and the failure pointed at the script rather than the code. The lesson is
recorded because it is easy to reintroduce: `android.yml` now fails if any `scripts/patch-*.py`
reappears.

`compileSdk` is 36 while `targetSdk` intentionally stays at 28, which keeps the legacy
app-home ELF execution behaviour the runtime needs. That makes this build suitable for
sideloading, not Play Store distribution.

## CI build

Open **Actions → Android APK**. The workflow installs Android API 36 / Build Tools 36.0.0,
reconstructs and extracts the source archive, asserts the expected changes, builds ARM64 PRoot
and the Debian rootfs, runs the Kotlin core tests, builds the debug APK, verifies the embedded
rootfs SHA-256 against its sidecar, and uploads both the APK artifact and a draft release.

`.github/workflows/android.yml` is the only build definition.

`android.yml` runs on `push` to `main`, on `pull_request`, and on manual dispatch. It is
serialized per branch (`concurrency` + `cancel-in-progress`), so a burst of pushes does not
start a build per commit and cancel them against each other. Pull requests get read-only
permissions and never publish.

## What the runtime does

- Rootfs archive is SHA-256 verified **streaming** from the APK assets, without copying the
  multi-hundred-megabyte archive into cache first.
- Extraction goes through `SafeTarExtractor`: absolute paths, `..` traversal (including
  backslash disguises), symlinks resolving outside the root, and hard links that never resolve
  inside the root are all rejected. Device nodes, FIFOs and sockets are skipped. Hard links are
  materialized with `link(2)` and fall back to a copy.
- The staged tree is promoted by `RootfsPromoter`, which degrades atomically from `rename` to a
  plain move to a recursive copy. `rename(2)` on a directory is refused on some Android
  builds even inside app-private storage, and this was observed on a real device.
- The DSH loopback port is negotiated at launch (`LoopbackPortChooser`) instead of hard-coding
  3080, so a busy port cannot hand the credential-bearing startup URL to another listener.
- Startup failures surface a bounded, redacted tail of the child process output
  (`ProcessOutputTail`): 6 lines, 180 characters each, URLs and secret-like keys removed.

## chroot cleanup

`chroot` requires Root and is never selected automatically. Its cleanup covers two distinct
leak scenarios:

- **Normal or failed exit** — `cleanup()` sends `SIGTERM`, reaps DSH with `wait`, then unmounts
  in reverse order. DSH is backgrounded so its PID is available. `trap 'exit 143' HUP INT TERM`
  routes signals into the same cleanup.
- **SIGKILL / service reclaimed** — the script runs under `unshare -m`, so the kernel tears the
  private mount table down when the last process in it dies.

Devices without `unshare` fall back to the ordered cleanup without namespace protection.

## Local build requirements

- JDK 17
- Android SDK platform 36 and Build Tools 36.0.0
- Android NDK r28 for the PRoot payload (`ANDROID_NDK_HOME`)
- Docker Buildx + QEMU for the Debian ARM64 rootfs

```bash
./scripts/build-proot.sh      # ARM64 PRoot into app/src/main/jniLibs
./scripts/build-runtime.sh    # Debian + Node 24 + DSH into app/src/main/assets/runtime
./gradlew :core:test          # unit tests, including SafeTarExtractorTest
./gradlew :app:assembleDebug
```

## Important

- This is an engineering baseline; successful operation on every Android device is not claimed.
- Unrooted devices use PRoot. `chroot` requires a rooted device and explicit privilege handling.
- PRoot is not a kernel security boundary.
- DSH is launched on loopback only. Do not expose its control endpoint to untrusted networks.
- Review the bundled README and THIRD_PARTY_NOTICES before redistribution.

## Changelog

### 2026-12-08 — merged two divergent branches, committed everything to source

Two lines of work had been evolving separately, each missing what the other had, so this is a
merge rather than a new version:

- kept the safety layer — `SafeTarExtractor`, `RootfsPromoter` (three-stage promotion),
  `RuntimeInstallPolicy` — and the negotiated loopback port;
- merged in startup diagnostics (`ProcessOutputTail`), graceful child termination
  (`destroy()` then `waitFor(1500ms)` before `destroyForcibly()`), hard-link extraction, and
  `gzip -9 -n` rootfs compression;
- chroot cleanup now stacks both fixes: `unshare -m` for SIGKILL, and terminate/reap-before-
  unmount plus signal traps for the normal path.

The ~22 CI-side Python source-rewriting scripts are gone; source and artifact can no longer
drift.

### 2026-12-07 — fixed first-launch asset name regression

`RuntimeInstaller.ARCHIVE_ASSET` had become `runtime/debian-arm64.tar.gzipip`. The asset
preparer replaced the literal `debian-arm64.tar.gz`, which still matches as a prefix inside an
already-normalized `.tar.gzip`, so running it twice produced `.gzipip`. The APK built fine and
then could not open its own rootfs on first launch. The preparer is now idempotent, the test
runs it twice, and CI asserts the exact constant.
