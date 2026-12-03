#!/usr/bin/env python3
"""test-early-input.py — verify the cold-start early-input queue.

The title paints before the JS module graph loads, so taps made in that
window used to be lost. The inline script in index.html queues them and
main.js replays them at boot. Tests (each on a fresh cold context):
  1. early START click  -> race starts once boot finishes
  2. early diff click   -> Legend selected after boot
  3. early Enter key    -> race starts once boot finishes
  4. static title       -> statBlocks already filled at first paint
     (before main.js runs), i.e. the title is complete with zero JS
Also asserts 0 console/page errors throughout.
Usage: ~/workspace/.venv-pw/bin/python tools/test-early-input.py
"""
import os
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"

CHROME = os.path.expanduser(
    "~/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell")
CHROME2 = os.path.expanduser(
    "~/.cache/ms-playwright/chromium-1248/chrome-linux/chrome")


def main():
    os.chdir(GAME)
    httpd = ThreadingHTTPServer(("127.0.0.1", 8769), SimpleHTTPRequestHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    from playwright.sync_api import sync_playwright
    exe = CHROME if os.path.exists(CHROME) else CHROME2
    failures = []

    def check(name, cond, detail=""):
        print(("PASS " if cond else "FAIL ") + name + (f" ({detail})" if detail else ""))
        if not cond:
            failures.append(name)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=exe, args=[
            "--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader",
            "--autoplay-policy=no-user-gesture-required"])

        # ---- 1. early START click
        ctx = browser.new_context(viewport={"width": 1280, "height": 720})
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.goto("http://127.0.0.1:8769/index.html", wait_until="commit")
        # Click while the module graph is still loading: __game must not
        # exist yet, otherwise this is not an "early" click at all.
        booted = page.evaluate("!!window.__game")
        box = page.evaluate("""() => { const r = document.getElementById('startBtn').getBoundingClientRect();
            return [r.x + r.width / 2, r.y + r.height / 2]; }""")
        page.mouse.click(box[0], box[1])
        queued = page.evaluate("window.__early && window.__early.length")
        try:
            page.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=30000)
            raced = True
        except Exception:
            raced = False
        check("early START click -> race starts", raced and not booted,
              f"booted_before_click={booted} queued={queued}")
        check("no errors (early START)", not errors, str(errors))
        ctx.close()

        # ---- 2. early diff click (Legend)
        ctx = browser.new_context(viewport={"width": 1280, "height": 720})
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.goto("http://127.0.0.1:8769/index.html", wait_until="commit")
        box = page.evaluate("""() => { const r = document.querySelector('[data-diff=legend]').getBoundingClientRect();
            return [r.x + r.width / 2, r.y + r.height / 2]; }""")
        page.mouse.click(box[0], box[1])
        try:
            page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=30000)
            sel = page.evaluate("document.querySelector('[data-diff=legend]').classList.contains('sel')")
        except Exception:
            sel = False
        check("early diff click -> Legend selected", sel)
        check("no errors (early diff)", not errors, str(errors))
        ctx.close()

        # ---- 3. early Enter key
        ctx = browser.new_context(viewport={"width": 1280, "height": 720})
        page = ctx.new_page()
        errors = []
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.goto("http://127.0.0.1:8769/index.html", wait_until="commit")
        # Wait until the inline queue script has run (parser reached it)
        # but the module graph has NOT booted yet — that is the window
        # the queue exists for. (Without this wait, the keypress can land
        # before the parser even reaches the inline script.)
        page.wait_for_function("window.__early !== undefined && !window.__game", timeout=15000)
        page.keyboard.press("Enter")
        try:
            page.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=30000)
            raced = True
        except Exception:
            raced = False
        check("early Enter key -> race starts", raced)
        check("no errors (early Enter)", not errors, str(errors))
        ctx.close()

        # ---- 4. static title content at first paint (no JS yet)
        ctx = browser.new_context(viewport={"width": 1280, "height": 720})
        page = ctx.new_page()
        page.goto("http://127.0.0.1:8769/index.html", wait_until="commit")
        page.wait_for_function(
            "performance.getEntriesByType('paint').some(e => e.name === 'first-contentful-paint')",
            timeout=15000)
        static = page.evaluate("""() => ({
            stats: document.getElementById('statBlocks').children.length,
            statText: document.getElementById('statBlocks').innerText.replace(/\\n/g, '|'),
            howto: document.getElementById('howto').textContent,
            lang: document.getElementById('langBtn').textContent,
            booted: !!window.__game,
        })""")
        check("statBlocks filled at first paint", static["stats"] == 6,
              f"children={static['stats']} text={static['statText']!r} booted={static['booted']}")
        check("howto/lang match post-boot text",
              static["howto"] == "Arrows / WASD drive · SPACE nitro · P pause · M music · N sfx · R restart · C camera"
              and static["lang"] == "🌐 en",
              f"howto={static['howto']!r} lang={static['lang']!r}")
        ctx.close()
        browser.close()

    print("VERDICT:", "PASS" if not failures else f"FAIL {failures}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
