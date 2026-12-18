#!/usr/bin/env python3
"""Stop the DSH WebView from pinch / double-tap zooming by pinning the page viewport.

The DSH frontend serves
  <meta name="viewport" content="width=device-width, initial-scale=1">
with no `maximum-scale` and no `user-scalable=no`, which the WebView zoom rules treat as a
ZOOMABLE page. On such pages the WebSettings zoom flags do not block pinch-zoom, so a stray
two-finger touch still rescales it. (Those switches are therefore deliberately NOT used.)

The real fix is to rewrite the viewport to a non-zoomable one
  width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no
right after the page loads, via a WebViewClient.onPageFinished hook. That flips the page to
non-zoomable, which is what actually stops pinch and double-tap zoom.

Idempotent and anchor-pinned: it inserts once after the unique WebViewClient assignment and
fails loudly if that anchor is missing or ambiguous, so a moved source never silently no-ops.
"""
import io
import sys

CLIENT_ANCHOR = "        webView.webViewClient = object : WebViewClient() {\n"

CLIENT_BEFORE = """        // DSH serves a viewport without maximum-scale, which WebView treats as zoomable;
        // the settings zoom flags do not stop pinch-zoom on such pages. Rewrite the viewport
        // after load to a non-zoomable one so a stray two-finger pinch cannot rescale it.
        val forceNoPageZoom =
            "(function(){var m=document.querySelector('meta[name=\\"viewport\\"]');" +
                "var c='width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no';" +
                "if(m){m.setAttribute('content',c);}else{m=document.createElement('meta');" +
                "m.name='viewport';m.setAttribute('content',c);document.head.appendChild(m);}})();"
"""

CLIENT_AFTER = CLIENT_ANCHOR + """            override fun onPageFinished(view: WebView, url: String) {
                super.onPageFinished(view, url)
                view.evaluateJavascript(forceNoPageZoom, null)
            }
"""


def fail(message: str) -> int:
    print(message, file=sys.stderr)
    return 1


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: apply-webview-nozoom.py <MainActivity.kt>", file=sys.stderr)
        return 2

    path = sys.argv[1]
    with io.open(path, "r", encoding="utf-8") as handle:
        source = handle.read()

    if "forceNoPageZoom" in source:
        print("WebView page-zoom already neutralised; no change")
        return 0

    if source.count(CLIENT_ANCHOR) != 1:
        return fail(
            "expected exactly one WebViewClient assignment anchor, found %d"
            % source.count(CLIENT_ANCHOR)
        )

    source = source.replace(CLIENT_ANCHOR, CLIENT_BEFORE + CLIENT_AFTER, 1)
    if "user-scalable=no" not in source or "onPageFinished" not in source:
        return fail("patch did not apply")

    with io.open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(source)
    print("WebView page-zoom neutralised in %s" % path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
