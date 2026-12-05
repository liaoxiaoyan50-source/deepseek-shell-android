#!/usr/bin/env python3
"""Apply the single-screen Android host UI fix to the archived MainActivity."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: patch-single-screen-ui.py <MainActivity.kt>")

path = Path(sys.argv[1])
source = path.read_text(encoding="utf-8")


def replace_once(old: str, new: str, label: str) -> None:
    global source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"{label}: expected one source match, found {count}")
    source = source.replace(old, new, 1)


def replace_method(start: str, end: str, replacement: str, label: str) -> None:
    global source
    start_marker = "    " + start
    end_marker = "    " + end
    if source.count(start_marker) != 1:
        raise SystemExit(f"{label}: expected one method start, found {source.count(start_marker)}")
    begin = source.index(start_marker)
    finish = source.find(end_marker, begin + len(start_marker))
    if finish < 0:
        raise SystemExit(f"{label}: next method boundary not found: {end}")
    source = source[:begin] + replacement.rstrip() + "\n\n" + source[finish:]

replace_once(
    "import android.widget.Button\n",
    "import android.widget.Button\nimport android.widget.FrameLayout\n",
    "FrameLayout import",
)
replace_once(
    "    private lateinit var webView: WebView\n",
    "    private lateinit var webView: WebView\n"
    "    private lateinit var consolePanel: LinearLayout\n"
    "    private lateinit var openHarnessButton: Button\n"
    "    private var harnessUrl: String? = null\n"
    "    private var showingHarness = false\n"
    "    private var harnessPageRequested = false\n",
    "screen state fields",
)

build_layout = '''    private fun buildLayout() {
        val root = FrameLayout(this).apply {
            setBackgroundColor(android.graphics.Color.rgb(15, 23, 42))
        }
        consolePanel = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(android.graphics.Color.rgb(15, 23, 42))
            layoutParams = FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT,
            )
        }
        val header = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(18), dp(14), dp(18), dp(12))
            setBackgroundColor(android.graphics.Color.rgb(17, 24, 39))
        }
        val title = TextView(this).apply {
            text = "DEEPSEEK SHELL"
            textSize = 17f
            setTextColor(android.graphics.Color.WHITE)
            typeface = android.graphics.Typeface.DEFAULT_BOLD
        }
        statusText = TextView(this).apply {
            text = "未启动"
            textSize = 14f
            setTextColor(android.graphics.Color.rgb(147, 197, 253))
            setPadding(0, dp(7), 0, 0)
        }
        detailText = TextView(this).apply {
            text = "Debian ARM64 · Node.js 24 · PRoot · DSH Web"
            textSize = 12f
            setTextColor(android.graphics.Color.LTGRAY)
            setPadding(0, dp(3), 0, 0)
        }
        modeButton = Button(this).apply {
            text = "模式：PRoot（免 Root）"
            setOnClickListener {
                useRootChroot = !useRootChroot
                text = if (useRootChroot) "模式：chroot（需要 Root）" else "模式：PRoot（免 Root）"
                showStatus("运行模式已切换", if (useRootChroot) "下一次启动会调用 su，请确认 Root 授权" else "无需 Root，使用 PRoot 用户态容器")
            }
        }
        actionButton = Button(this).apply {
            text = "启动 Debian"
            setOnClickListener { onRuntimeButtonClicked() }
        }
        openHarnessButton = Button(this).apply {
            text = "打开 Harness"
            visibility = View.GONE
            setOnClickListener { showHarness() }
        }
        header.addView(title)
        header.addView(statusText)
        header.addView(detailText)
        header.addView(modeButton)
        header.addView(actionButton)
        header.addView(openHarnessButton)

        hintText = TextView(this).apply {
            text = "首次运行将从 APK 内初始化 Debian ARM64 运行环境，请保持设备有足够的可用存储空间。"
            textSize = 13f
            setTextColor(android.graphics.Color.LTGRAY)
            gravity = Gravity.CENTER
            setPadding(dp(28), dp(18), dp(28), dp(18))
            layoutParams = LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                0,
                1f,
            )
        }
        consolePanel.addView(header)
        consolePanel.addView(hintText)

        webView = WebView(this).apply {
            visibility = View.GONE
            layoutParams = FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT,
            )
        }
        root.addView(webView)
        root.addView(consolePanel)
        setContentView(root)
    }'''

replace_method("private fun buildLayout() {", "private fun configureWebView()", build_layout, "buildLayout")

update_and_screens = '''    private fun updateButton() {
        actionButton.text = if (runtimeBinder?.isRunning == true) "停止运行" else "启动 Debian"
        openHarnessButton.visibility =
            if (runtimeBinder?.isRunning == true && harnessUrl != null) View.VISIBLE else View.GONE
    }

    private fun showConsole(clearWebContent: Boolean = false) {
        showingHarness = false
        webView.visibility = View.GONE
        consolePanel.visibility = View.VISIBLE
        if (clearWebContent) {
            harnessPageRequested = false
            webView.stopLoading()
            webView.loadUrl("about:blank")
            webView.clearHistory()
        }
    }

    private fun showHarness() {
        val url = harnessUrl ?: return
        if (!DshStartupUrlParser.isAllowedWebViewUrl(url)) {
            showStatus("安全检查失败", "拒绝加载非本机 Harness 地址")
            return
        }
        showingHarness = true
        consolePanel.visibility = View.GONE
        webView.visibility = View.VISIBLE
        if (!harnessPageRequested) {
            harnessPageRequested = true
            webView.loadUrl(url)
        }
    }'''

replace_method("private fun updateButton() {", "override fun onRuntimeState(", update_and_screens, "screen switching methods")

runtime_states = '''    override fun onRuntimeState(state: String, detail: String?) {
        showStatus(state, detail)
        if (state == "已停止" || state == "启动失败" || state == "已退出") {
            harnessUrl = null
            showConsole(clearWebContent = true)
        }
        updateButton()
    }'''
replace_method("override fun onRuntimeState(", "override fun onRuntimeUrl(", runtime_states, "runtime state observer")

runtime_urls = '''    override fun onRuntimeUrl(url: String) {
        if (!DshStartupUrlParser.isAllowedWebViewUrl(url)) {
            harnessUrl = null
            showConsole(clearWebContent = true)
            showStatus("安全检查失败", "拒绝加载非本机 Harness 地址")
            updateButton()
            return
        }
        harnessUrl = url
        showHarness()
        updateButton()
    }'''
replace_method("override fun onRuntimeUrl(", "private fun showStatus(", runtime_urls, "runtime URL observer")

back = '''    override fun onBackPressed() {
        if (::webView.isInitialized && showingHarness) {
            if (webView.canGoBack()) webView.goBack() else showConsole()
        } else {
            super.onBackPressed()
        }
    }'''
replace_method("override fun onBackPressed()", "override fun onDestroy()", back, "Back navigation")

path.write_text(source, encoding="utf-8")
print(f"Applied mutually exclusive screen navigation to {path}")
