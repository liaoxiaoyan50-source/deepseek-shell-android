# DeepSeek Shell Android

Kotlin-based Android shell project bundling Debian ARM64 userspace, Node.js 24, DeepSeek Harness (DSH), PRoot/chroot launch support, and an embedded Android WebView.

## Source archive

The source project is stored in three ordered binary chunks under `payload/`. Reconstruct and extract it with:

```bash
cat payload/source.tar.xz.part* > DeepSeekShell-Android-project.tar.xz
mkdir -p deepseek-shell-android
tar -xJf DeepSeekShell-Android-project.tar.xz -C deepseek-shell-android
patch --directory deepseek-shell-android -p1 < patches/android-api-36.patch
```

The patch raises `compileSdk` to 36 while intentionally retaining `targetSdk=28`. The standalone source ZIP delivered with this project already includes this change.

## CI build

Open **Actions → Android APK**. The workflow installs Android API 36 / Build Tools 36.0.0, reconstructs and extracts the source archive, applies the compatibility patch, builds ARM64 PRoot and the Debian rootfs, runs Kotlin core tests, builds the debug APK, and uploads the `deepseek-shell-debug-apk` artifact.

## Important

- This is an engineering baseline; successful operation on every Android device is not claimed.
- Unrooted devices use PRoot. `chroot` requires a rooted device and explicit privilege handling.
- PRoot is not a kernel security boundary.
- DSH is launched on loopback only. Do not expose its control endpoint to untrusted networks.
- Review the bundled README and THIRD_PARTY_NOTICES before redistribution.
