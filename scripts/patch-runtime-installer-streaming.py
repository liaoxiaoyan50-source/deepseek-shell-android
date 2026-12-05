#!/usr/bin/env python3
"""Patch RuntimeInstaller to hash APK assets directly and avoid a cache-file copy."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-runtime-installer-streaming.py <RuntimeInstaller.kt>")

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")


def replace_once(old: str, new: str, label: str) -> None:
    global source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count}")
    source = source.replace(old, new, 1)


replace_once(
    "import io.github.deepseekshell.core.RuntimeArchiveVerifier\n",
    "import java.security.MessageDigest\n",
    "SHA-256 import",
)
replace_once(
    "import java.io.FileOutputStream\n",
    "import java.io.FileOutputStream\nimport java.io.InputStream\n",
    "InputStream import",
)

old_block = '''        val archive = File(context.cacheDir, "debian-arm64.tar.gz")
        try {
            context.assets.open(ARCHIVE_ASSET).use { input ->
                FileOutputStream(archive).use { output -> input.copyTo(output) }
            }
        } catch (error: Exception) {
            throw RuntimePayloadMissingException(
                "APK 内没有 Debian rootfs。将 runtime/debian-arm64.tar.gz 放入 app/src/main/assets 后重新打包。",
                error,
            )
        }

        if (!RuntimeArchiveVerifier.matches(archive, expectedHash)) {
            archive.delete()
            throw SecurityException("Debian 运行时 SHA-256 校验失败，拒绝解包")
        }

        val tempRoot = File(runtimeDir, "rootfs.installing")
        tempRoot.deleteRecursively()
        tempRoot.mkdirs()
        try {
            extractTarGz(archive, tempRoot)
            check(File(tempRoot, "usr/bin/node").exists()) { "运行时归档缺少 /usr/bin/node" }
            check(File(tempRoot, "usr/bin/dsh").exists()) { "运行时归档缺少 /usr/bin/dsh" }

            rootFs.deleteRecursively()
            check(tempRoot.renameTo(rootFs)) { "无法将 Debian rootfs 切换到正式目录" }
            marker.writeText(expectedHash.lowercase())
        } catch (error: Exception) {
            tempRoot.deleteRecursively()
            throw error
        } finally {
            archive.delete()
        }
'''
new_block = '''        try {
            verifyAssetSha256(expectedHash)
        } catch (error: SecurityException) {
            throw error
        } catch (error: Exception) {
            throw RuntimePayloadMissingException(
                "APK 内没有 Debian rootfs。将 runtime/debian-arm64.tar.gz 放入 app/src/main/assets 后重新打包。",
                error,
            )
        }

        val tempRoot = File(runtimeDir, "rootfs.installing")
        tempRoot.deleteRecursively()
        tempRoot.mkdirs()
        try {
            context.assets.open(ARCHIVE_ASSET).use { input ->
                extractTarGz(input, tempRoot)
            }
            check(File(tempRoot, "usr/bin/node").exists()) { "运行时归档缺少 /usr/bin/node" }
            check(File(tempRoot, "usr/bin/dsh").exists()) { "运行时归档缺少 /usr/bin/dsh" }

            rootFs.deleteRecursively()
            check(tempRoot.renameTo(rootFs)) { "无法将 Debian rootfs 切换到正式目录" }
            marker.writeText(expectedHash.lowercase())
        } catch (error: Exception) {
            tempRoot.deleteRecursively()
            throw error
        }
'''
replace_once(old_block,new_block,"asset verification and extraction flow")

anchor = "    private fun extractTarGz(archive: File, destination: File) {"
helper = '''    private fun verifyAssetSha256(expectedHash: String) {
        val digest = MessageDigest.getInstance("SHA-256")
        context.assets.open(ARCHIVE_ASSET).buffered().use { input ->
            val buffer = ByteArray(64 * 1024)
            while (true) {
                val count = input.read(buffer)
                if (count < 0) break
                digest.update(buffer, 0, count)
            }
        }
        val hex = "0123456789abcdef"
        val actualHash = buildString(digest.digest().size * 2) {
            digest.digest().forEach { byte ->
                val value = byte.toInt() and 0xff
                append(hex[value ushr 4])
                append(hex[value and 0x0f])
            }
        }
        if (!actualHash.equals(expectedHash, ignoreCase = true)) {
            throw SecurityException("Debian 运行时 SHA-256 校验失败，拒绝解包")
        }
    }

'''
replace_once(anchor,helper+"    private fun extractTarGz(compressedInput: InputStream, destination: File) {","extractor input stream signature")

replace_once(
    "            GzipCompressorInputStream(BufferedInputStream(archive.inputStream())),\n",
    "            GzipCompressorInputStream(BufferedInputStream(compressedInput)),\n",
    "gzip input source",
)

replace_once(
    "                Files.copy(sourcePath, destinationPath)\n",
    "                runCatching {\n"
    "                    Files.createLink(destinationPath, sourcePath)\n"
    "                }.getOrElse {\n"
    "                    Files.copy(sourcePath, destinationPath)\n"
    "                }\n",
    "hard-link materialization",
)

path.write_text(source, encoding="utf-8")
print(f"Patched direct streaming and hash verification in {path}")
