#!/usr/bin/env python3
"""smoke.py — quick 3D smoke test: title loads, START enters race, screenshots."""
import os, sys, threading, time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell")
CHROME2 = os.path.expanduser("~/.cache/ms-playwright/chromium-1248/chrome-linux/chrome")

def find_chrome():
    for p in (CHROME, CHROME2):
        if os.path.exists(p):
            return p
    return None

def main():
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8766/index.html"
    outdir = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/smoke3d")
    outdir.mkdir(parents=True, exist_ok=True)
    os.chdir(GAME)
    httpd = ThreadingHTTPServer(("127.0.0.1", 8766), SimpleHTTPRequestHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    from playwright.sync_api import sync_playwright
    exe = find_chrome()
    assert exe, "no chromium"
    errors, failed = [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=exe, args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: failed.append(f"failed: {r.url}"))
        page.on("response", lambda r: failed.append(f"http{r.status}: {r.url}") if r.status >= 400 else None)
        page.goto(url)
        page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=20000)
        page.wait_for_timeout(2500)
        page.screenshot(path=str(outdir / "title.png"))
        print("title ok", page.evaluate("window.__game"))
        page.click("#startBtn")
        try:
            page.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=5000)
        except Exception:
            page.keyboard.press("Enter")
            page.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=5000)
        page.wait_for_timeout(4500)  # countdown + a bit of driving
        page.keyboard.down("ArrowUp")
        page.wait_for_timeout(6000)
        page.screenshot(path=str(outdir / "race.png"))
        print("race state", page.evaluate("window.__game"))
        page.keyboard.up("ArrowUp")
        page.close()
        browser.close()
    print("ERRORS:", errors if errors else "none")
    print("FAILED REQ:", failed if failed else "none")

if __name__ == "__main__":
    main()
