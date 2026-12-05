#!/usr/bin/env python3
"""Add a safe Android document-picker action for exporting DSH startup diagnostics."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-diagnostics-export.py <MainActivity.kt>")

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")


def replace_once(old: str, new: str, label: str) -> None:
    global source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count}")
    source = source.replace(old, new, 1)


replace_once(
    "import android.widget.Button\n",
    "import android.widget.Button\n"
    "import java.io.File\n"
    "import java.io.IOException\n"
    "import java.nio.charset.StandardCharsets\n",
    "diagnostic export imports",
)
replace_once(
    "    private var harnessPageRequested = false\n",
    "    private var harnessPageRequested = false\n"
    "    private lateinit var exportDiagnosticsButton: Button\n"
    "    private var pendingDiagnosticsLog: File? = null\n"
    "    private val exportDiagnosticsRequestCode = 7301\n"
    "    private val maxDiagnosticsExportBytes = 2 * 1024 * 1024\n",
    "diagnostic export state",
)
replace_once(
    "        header.addView(openHarnessButton)\n",
    "        header.addView(openHarnessButton)\n"
    "        exportDiagnosticsButton = Button(this).apply {\n"
    "            text = \"导出启动诊断\"\n"
    "            visibility = View.GONE\n"
    "            setOnClickListener { exportLatestDiagnostics() }\n"
    "        }\n"
    "        header.addView(exportDiagnosticsButton)\n",
    "diagnostic export button",
)
replace_once(
    "        openHarnessButton.visibility =\n"
    "            if (runtimeBinder?.isRunning == true && harnessUrl != null) View.VISIBLE else View.GONE\n",
    "        openHarnessButton.visibility =\n"
    "            if (runtimeBinder?.isRunning == true && harnessUrl != null) View.VISIBLE else View.GONE\n"
    "        exportDiagnosticsButton.visibility =\n"
    "            if (statusText.text.toString() == \"启动失败\" && latestDiagnosticsLog() != null) View.VISIBLE else View.GONE\n",
    "diagnostic export visibility",
)

methods = '''    private fun latestDiagnosticsLog(): File? {
        val logDirectory = File(filesDir, "dsh-home/logs")
        return logDirectory.listFiles()
            ?.filter { it.isFile && it.extension.equals("log", ignoreCase = true) }
            ?.maxByOrNull { it.lastModified() }
    }

    private fun exportLatestDiagnostics() {
        val log = latestDiagnosticsLog()
        if (log == null) {
            showStatus("暂无启动诊断日志", "DSH 尚未生成可导出的日志文件")
            return
        }
        pendingDiagnosticsLog = log
        val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply {
            addCategory(Intent.CATEGORY_OPENABLE)
            type = "text/plain"
            putExtra(Intent.EXTRA_TITLE, "dsh-startup-diagnostics.log")
        }
        try {
            startActivityForResult(intent, exportDiagnosticsRequestCode)
        } catch (error: Exception) {
            pendingDiagnosticsLog = null
            showStatus("无法导出诊断日志", error.message ?: error.javaClass.simpleName)
        }
    }

    private fun sanitizeDiagnosticLine(line: String): String {
        if (credentialPattern.containsMatchIn(line)) return "<含凭据字段的整行内容已脱敏>"
        return line.replace(diagnosticUrlPattern, "<URL 已脱敏>").take(4000)
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != exportDiagnosticsRequestCode) return
        val log = pendingDiagnosticsLog
        pendingDiagnosticsLog = null
        val uri = data?.data
        if (resultCode != RESULT_OK || uri == null || log == null) return

        try {
            val output = contentResolver.openOutputStream(uri)
                ?: throw IOException("无法打开目标文件")
            output.bufferedWriter(StandardCharsets.UTF_8).use { writer ->
                log.bufferedReader(StandardCharsets.UTF_8).use { reader ->
                    var writtenBytes = 0
                    while (true) {
                        val line = reader.readLine() ?: break
                        val safeLine = sanitizeDiagnosticLine(line)
                        val record = "$safeLine\\n"
                        val recordBytes = record.toByteArray(StandardCharsets.UTF_8).size
                        if (writtenBytes + recordBytes > maxDiagnosticsExportBytes) {
                            writer.appendLine("[诊断日志超过 2 MiB，后续内容已截断]")
                            break
                        }
                        writer.write(record)
                        writtenBytes += recordBytes
                    }
                }
            }
            showStatus("诊断日志已导出", "请检查并遮盖任何个人信息后再分享")
        } catch (error: Exception) {
            showStatus("导出诊断失败", error.message ?: error.javaClass.simpleName)
        }
    }
'''
anchor="    private fun showConsole(clearWebContent: Boolean = false) {"
replace_once(anchor, methods+"\n"+anchor, "diagnostic export handlers")

replace_once(
    "class MainActivity : Activity(), RuntimeService.Observer {",
    "class MainActivity : Activity(), RuntimeService.Observer {\n"
    "    companion object {\n"
    "        private val credentialPattern = Regex(\n"
    "            \"\"\"(?i)(access[_-]?token|refresh[_-]?token|client[_-]?secret|api[_-]?key|apikey|authorization|bearer|password|passwd|secret|token)\"\"\",\n"
    "        )\n"
    "        private val diagnosticUrlPattern = Regex(\"\"\"https?://[^\\\\s\\\"'<>]+\"\"\", RegexOption.IGNORE_CASE)\n"
    "    }\n",
    "diagnostic redaction patterns",
)

path.write_text(source, encoding="utf-8")
print(f"Added safe DSH diagnostics export to {path}")
