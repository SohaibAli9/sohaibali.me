#!/usr/bin/env python3
"""Drive the built site in real Chromium: footnote hover/pin, mobile disclosure, quick-jump palette.

Run with: uv run --with playwright python3 scripts/interact_check.py  (serves dist/ on :8812 itself)
Writes screenshots to $OUT (default /tmp) and exits non-zero on any failed check or console error.
"""

import functools
import http.server
import os
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.environ.get("OUT", "/tmp")
BASE = "http://127.0.0.1:8812"
failures = []


def check(cond, label):
    print(("ok   " if cond else "FAIL ") + label)
    if not cond:
        failures.append(label)


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(Quiet, directory=os.path.join(ROOT, "dist"))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 8812), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    httpd = serve()
    errors = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path="/usr/bin/chromium", args=["--no-sandbox"])

            page = browser.new_page(viewport={"width": 1440, "height": 900})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: m.type == "error" and errors.append(m.text))
            page.goto(BASE + "/")
            page.wait_for_load_state("networkidle")

            for y in range(0, 7000, 600):
                page.mouse.wheel(0, 600)
                page.wait_for_timeout(60)
            page.wait_for_load_state("networkidle")
            broken = page.eval_on_selector_all("img", "l => l.filter(i => !(i.complete && i.naturalWidth > 0)).map(i => i.src)")
            check(not broken, "every image on the home page loads %s" % (broken or ""))
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(100)
            page.hover('.fn-ref[data-fn="2"]')
            check(page.eval_on_selector('.sn[data-fn="2"]', "e => e.classList.contains('is-active')"), "hover [2] lights note 2")
            check(page.eval_on_selector('.fn-clause[data-fn="2"]', "e => e.classList.contains('is-active')"), "hover [2] underlines its clause")
            page.wait_for_timeout(300)
            opacity = page.eval_on_selector('.sn[data-fn="1"]', "e => getComputedStyle(e).opacity")
            check(float(opacity) < 0.5, "other notes recede while one is active (opacity %s)" % opacity)
            page.screenshot(path=os.path.join(OUT, "sohaibali-dir2-footnote-hover.png"))

            page.click('.fn-ref[data-fn="3"]')
            page.mouse.move(700, 850)
            page.wait_for_timeout(250)
            check(page.eval_on_selector('.sn[data-fn="3"]', "e => e.classList.contains('is-active') && e.classList.contains('is-pinned')"), "click [3] pins note 3")
            check(page.get_attribute('.fn-ref[data-fn="3"]', "aria-expanded") == "true", "pinned ref reports aria-expanded")
            page.hover('.sn[data-fn="1"]')
            check(page.eval_on_selector('.fn-ref[data-fn="1"]', "e => e.classList.contains('is-active')"), "hovering note 1 lights ref [1]")
            page.mouse.move(700, 850)
            page.keyboard.press("Escape")
            check(page.eval_on_selector(".sidenotes", "e => !e.classList.contains('has-active')"), "Escape clears the pin")

            page.keyboard.press("Control+k")
            check(page.eval_on_selector("[data-palette]", "d => d.open"), "Ctrl+K opens the palette")
            page.keyboard.type("lean")
            first = page.text_content('.pal-list li[aria-selected="true"] .pal-t')
            check(first and "Lean" in first, "typing 'lean' ranks a Lean result first (%s)" % first)
            page.screenshot(path=os.path.join(OUT, "sohaibali-dir2-palette.png"))
            page.keyboard.press("Escape")
            check(page.eval_on_selector("[data-palette]", "d => !d.open"), "Escape closes the palette")

            page.keyboard.press("/")
            page.keyboard.type("notes")
            with page.expect_navigation():
                page.keyboard.press("Enter")
            check(page.url.rstrip("/").endswith("/notes"), "'/' then 'notes' + Enter navigates to /notes/ (%s)" % page.url)

            page.goto(BASE + "/research/")
            page.keyboard.press("Control+k")
            page.keyboard.type("liftcert")
            page.keyboard.press("Enter")
            page.wait_for_function("location.hash === '#liftcert'")
            check(page.url.endswith("/research/#liftcert"), "palette jumps to an entry anchor (%s)" % page.url)

            mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
            mobile.on("pageerror", lambda e: errors.append(str(e)))
            mobile.goto(BASE + "/")
            mobile.wait_for_load_state("networkidle")
            h0 = mobile.eval_on_selector(".sidenotes", "e => e.getBoundingClientRect().height")
            check(h0 < 2, "mobile notes start collapsed (height %.1f)" % h0)
            mobile.tap('.fn-ref[data-fn="1"]')
            mobile.wait_for_timeout(400)
            h1 = mobile.eval_on_selector(".sidenotes", "e => e.getBoundingClientRect().height")
            check(h1 > 60, "tapping [1] opens an inline disclosure (height %.1f)" % h1)
            mobile.screenshot(path=os.path.join(OUT, "sohaibali-dir2-mobile-note.png"))
            mobile.tap('.fn-ref[data-fn="2"]')
            mobile.wait_for_timeout(400)
            check(mobile.eval_on_selector_all(".sn.is-open", "l => l.map(e => e.dataset.fn).join()") == "2", "tapping [2] swaps to note 2")
            overflow = mobile.evaluate("document.documentElement.scrollWidth - innerWidth")
            check(overflow <= 0, "no horizontal overflow at 390px (%dpx)" % overflow)
            for path in ("/research/", "/engineering/", "/notes/", "/hire/", "/notes/verifying-open-math-offline/", "/404.html"):
                mobile.goto(BASE + path)
                ov = mobile.evaluate("document.documentElement.scrollWidth - innerWidth")
                check(ov <= 0, "no horizontal overflow on %s (%dpx)" % (path, ov))
            browser.close()
    finally:
        httpd.shutdown()
    check(not errors, "no console or page errors %s" % (errors or ""))
    print("%d failure(s)" % len(failures))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
