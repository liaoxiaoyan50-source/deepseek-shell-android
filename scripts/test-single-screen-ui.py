#!/usr/bin/env python3
"""Structural regression test for mutually exclusive native-console / Harness screens."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: test-single-screen-ui.py <MainActivity.kt>")

source = Path(sys.argv[1]).read_text(encoding="utf-8")


def section(start: str, end: str) -> str:
    begin = source.find(start)
    if begin < 0:
        return ""
    finish = source.find(end, begin + len(start))
    return source[begin:] if finish < 0 else source[begin:finish]


layout = section("private fun buildLayout() {", "private fun configureWebView()")
console_screen = section("private fun showConsole(", "private fun showHarness(")
harness_screen = section("private fun showHarness(", "private fun onRuntimeButtonClicked()")
runtime_state = section("override fun onRuntimeState(", "override fun onRuntimeUrl(")
runtime_url = section("override fun onRuntimeUrl(", "private fun showStatus(")
back_handler = section("override fun onBackPressed()", "override fun onDestroy()")
update_button = section("private fun updateButton()", "private fun showConsole(")

checks = [
    ("uses a FrameLayout screen host", "import android.widget.FrameLayout" in source and "val root = FrameLayout(this)" in layout),
    ("creates a dedicated native console panel", "private lateinit var consolePanel: LinearLayout" in source and "consolePanel = LinearLayout(this)" in layout),
    ("places header and hint inside the console panel", "consolePanel.addView(header)" in layout and "consolePanel.addView(hintText)" in layout),
    ("keeps console and WebView as sibling full-screen screens", "root.addView(consolePanel)" in layout and "root.addView(webView)" in layout and "FrameLayout.LayoutParams.MATCH_PARENT" in layout),
    ("console screen hides WebView", "consolePanel.visibility = View.VISIBLE" in console_screen and "webView.visibility = View.GONE" in console_screen),
    ("Harness screen hides the complete console", "consolePanel.visibility = View.GONE" in harness_screen and "webView.visibility = View.VISIBLE" in harness_screen),
    ("returning to Harness preserves the existing WebView session", "if (!harnessPageRequested)" in harness_screen and "harnessPageRequested = false" in console_screen),
    ("runtime URL switches to Harness screen", "harnessUrl = url" in runtime_url and "showHarness()" in runtime_url),
    ("terminal runtime states return to console", "showConsole(clearWebContent = true)" in runtime_state),
    ("Back returns to console after WebView history is exhausted", "webView.canGoBack()" in back_handler and "webView.goBack()" in back_handler and "showConsole()" in back_handler),
    ("console exposes a return-to-Harness action only while ready", "openHarnessButton" in source and "openHarnessButton.visibility" in update_button),
]

failed = False
for description, passed in checks:
    print(f'{"PASS" if passed else "FAIL"}: {description}')
    failed |= not passed

if failed:
    raise SystemExit(1)

print("PASS: native console and Harness WebView are mutually exclusive screens")
