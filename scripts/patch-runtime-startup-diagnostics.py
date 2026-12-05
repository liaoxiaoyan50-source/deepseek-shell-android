#!/usr/bin/env python3
"""Patch RuntimeService to show safe child-process diagnostics on DSH startup failure."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-runtime-startup-diagnostics.py <RuntimeService.kt>")

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")


def replace_once(old: str, new: str, label: str) -> None:
    global source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected exactly one match, found {count}")
    source = source.replace(old, new, 1)


helper = r'''
private class ProcessOutputTail {
    companion object {
        private val urlPattern = Regex("""https?://[^\s"'<>]+""", RegexOption.IGNORE_CASE)
        private val secretPattern = Regex(
            """(?i)\b(token|access[_-]?token|secret|password|api[_-]?key|authorization)\b(\s*[:=]\s*)[^\s,;]+""",
        )
        private val sensitiveWordPattern = Regex(
            """(?i)\b(token|secret|password|api[_-]?key|authorization)\b""",
        )
    }

    private val maxLines = 6
    private val lines = mutableListOf<String>()

    @Synchronized
    fun add(rawLine: String) {
        if (rawLine.isBlank()) return
        val safeLine = if (sensitiveWordPattern.containsMatchIn(rawLine)) {
            "<含敏感字段的输出已隐藏>"
        } else {
            rawLine
                .replace(urlPattern, "<URL 已脱敏>")
                .replace(secretPattern, "$1$2<已脱敏>")
                .take(180)
        }
        if (lines.size == maxLines) lines.removeAt(0)
        lines += safeLine
    }

    @Synchronized
    fun summary(): String = lines.joinToString(" | ")
}
'''

replace_once(
    "import java.util.concurrent.CopyOnWriteArraySet\\n",
    "import java.util.concurrent.CopyOnWriteArraySet\\nimport java.util.concurrent.TimeUnit\\n",
    "graceful process termination import",
)

replace_once(
    "                startedProcess?.destroyForcibly()",
    "                startedProcess?.let { child ->\\n"
    "                    runCatching {\\n"
    "                        child.destroy()\\n"
    "                        if (!child.waitFor(1_500, TimeUnit.MILLISECONDS)) child.destroyForcibly()\\n"
    "                    }.onFailure { child.destroyForcibly() }\\n"
    "                }",
    "graceful startup failure cleanup",
)

anchor = "class RuntimeService : Service() {"
replace_once(anchor, helper + "\n" + anchor, "output-tail helper")

replace_once(
    "        scope.launch {\n            var startedProcess: Process? = null\n            try {",
    "        scope.launch {\n"
    "            var startedProcess: Process? = null\n"
    "            val outputTail = ProcessOutputTail()\n"
    "            try {",
    "output-tail instance",
)

replace_once(
    "                                val parsed = DshStartupUrlParser.parse(line)\n"
    "                                if (parsed != null) startupUrl.complete(parsed)\n"
    "                                // Intentionally do not log DSH's startup URL; it contains a per-process credential.",
    "                                val parsed = DshStartupUrlParser.parse(line)\n"
    "                                if (parsed != null) {\n"
    "                                    startupUrl.complete(parsed)\n"
    "                                } else {\n"
    "                                    outputTail.add(line)\n"
    "                                }\n"
    "                                // The URL contains a per-process credential; never store or display it.",
    "process output capture",
)

replace_once(
    "                        if (!startupUrl.isCompleted) {\n"
    "                            startupUrl.completeExceptionally(IOException(\"DSH 进程已退出，未收到本机 Web 地址\"))\n"
    "                        }",
    "                        if (!startupUrl.isCompleted) {\n"
    "                            val exitCode = if (!child.isAlive) {\n"
    "                                runCatching { child.exitValue() }.getOrNull()\n"
    "                            } else null\n"
    "                            val message = buildString {\n"
    "                                append(\"DSH 进程已退出，未收到本机 Web 地址\")\n"
    "                                exitCode?.let { append(\"，exit=\").append(it) }\n"
    "                                val recentOutput = outputTail.summary()\n"
    "                                if (recentOutput.isNotBlank()) append(\"；最近输出：\").append(recentOutput)\n"
    "                            }\n"
    "                            startupUrl.completeExceptionally(IOException(message))\n"
    "                        }",
    "process exit diagnostic",
)

replace_once(
    "                    updateState(\"启动失败\", error.message ?: error.javaClass.simpleName)",
    "                    val message = buildString {\n"
    "                        append(error.message ?: error.javaClass.simpleName)\n"
    "                        val recentOutput = outputTail.summary()\n"
    "                        if (recentOutput.isNotBlank() && !error.message.orEmpty().contains(\"最近输出：\")) {\n"
    "                            append(\"；最近输出：\").append(recentOutput)\n"
    "                        }\n"
    "                    }\n"
    "                    updateState(\"启动失败\", message)",
    "startup exception diagnostic",
)

path.write_text(source, encoding="utf-8")
print(f"Patched safe DSH startup diagnostics in {path}")
