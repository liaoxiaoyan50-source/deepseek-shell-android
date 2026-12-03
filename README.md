# DeepSeek Shell Android

Kotlin-based Android shell project bundling Debian ARM64 userspace, Node.js 24, DeepSeek Harness (DSH), PRoot/chroot launch support, and an embedded Android WebView.

## Source archive

The source project is stored in three ordered binary chunks under `payload/`. To reconstruct it manually:

```bash
cat payload/source.tar.xz.part* > DeepSeekShell-Android-project.tar.xz
tar -xJf DeepSeekShell-Android-project.tar.xz
```

## CI build

Open **Actions → Android APK**. The workflow reconstructs and extracts the source archive, builds the ARM64 PRoot helpers and Debian rootfs, runs Kotlin core tests, builds the debug APK, and uploads the `deepseek-shell-debug-apk` artifact.

## Important

- This is an engineering baseline; successful operation on every Android device is not claimed.
- Unrooted devices use PRoot. `chroot` requires a rooted device and explicit privilege handling.
- PRoot is not a kernel security boundary.
- DSH is launched on loopback only. Do not expose its control endpoint to untrusted networks.
- Review the bundled README and THIRD_PARTY_NOTICES before redistribution.
