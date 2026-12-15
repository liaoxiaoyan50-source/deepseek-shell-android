#!/usr/bin/env python3
"""Disable WebView pinch / double-tap zoom in the extracted Android sources.

The DSH UI ships with a width=device-width viewport, but the host WebView keeps its
default built-in zoom, so a stray two-finger touch rescales the whole page. This pins
three WebSettings flags in MainActivity.configureWebView() to stop that.

It is idempotent and anchor-pinned: it inserts after the single, unique
`domStorageEnabled = true` line inside the `webView.settings.apply { ... }` block, and
fails loudly if that anchor is not found exactly once (so a moved source cannot pass
silently). It is the only source-rewriting script the workflow allows.
"""
import io
import sys


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: apply-webview-nozoom.py <MainActivity.kt>", file=sys.stderr)
        return 2

    path = sys.argv[1]
    with io.open(path, "r", encoding="utf-8") as handle:
        source = handle.read()

    if "setSupportZoom(false)" in source:
        print("WebView zoom already disabled; no change")
        return 0

    anchor = """            domStorageEnabled = true
"""
    if source.count(anchor) != 1:
        print(
            "expected exactly one 'domStorageEnabled = true' settings line, found %d"
            % source.count(anchor),
            file=sys.stderr,
        )
        return 1

    insertion = anchor + """            // A stray two-finger touch must not rescale the DSH UI. Disable the
            // WebView's built-in pinch/double-tap zoom; layout still follows the
            // width=device-width viewport declared by the web frontend.
            setSupportZoom(false)
            setBuiltInZoomControls(false)
            setDisplayZoomControls(false)
"""

    patched = source.replace(anchor, insertion, 1)
    if "setSupportZoom(false)" not in patched:
        print("patch did not apply", file=sys.stderr)
        return 1

    with io.open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(patched)
    print("WebView pinch-zoom disabled in %s" % path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
