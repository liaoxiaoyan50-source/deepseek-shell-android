# DeepSeek Shell Android

Kotlin-based Android shell project bundling a Debian ARM64 userspace, Node.js 24, DeepSeek Harness (DSH), PRoot/chroot launch support, and an embedded Android WebView.

## Source

The complete Gradle project is packaged in [DeepSeekShell-Android-project.zip](./DeepSeekShell-Android-project.zip). Extract it into a directory and open that directory in Android Studio.

## CI build

The GitHub Actions workflow in this repository extracts the source archive, builds the ARM64 PRoot helpers and Debian rootfs, runs Kotlin core tests, then builds and uploads the debug APK.

Open **Actions → Android APK** to inspect the run and download `deepseek-shell-debug-apk`.

## Important

- This is an engineering baseline, not a claim of successful testing on every Android device.
- Unrooted devices use PRoot; `chroot` requires a rooted device and explicit privilege handling.
- PRoot is not a kernel security boundary.
- DSH is launched on loopback only; do not expose its control endpoint to untrusted networks.
- Review the bundled README and THIRD_PARTY_NOTICES before redistribution.

