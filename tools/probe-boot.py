"""probe-boot.py — honest title-interactive timing: time from navigationStart
to window.__booted (end of main.js module evaluation = buttons live), plus
first-paint, using in-page performance marks (load-robust on this VM).
Median of 3 runs."""
import os, statistics, sys, threading, time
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

os.chdir(GAME)
httpd = ThreadingHTTPServer(("127.0.0.1", 8932), SimpleHTTPRequestHandler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()

from playwright.sync_api import sync_playwright

rows = []
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=find_chrome(),
                                 args=["--no-sandbox", "--use-gl=swiftshader",
                                       "--autoplay-policy=no-user-gesture-required"])
    for i in range(3):
        ctx = browser.new_context(viewport={"width": 1280, "height": 720})
        page = ctx.new_page()
        page.goto("http://127.0.0.1:8932/index.html")
        page.wait_for_function("window.__booted === true", timeout=30000)
        m = page.evaluate("""() => {
            const nav = performance.getEntriesByType('navigation')[0] || {};
            const paint = {};
            for (const e of performance.getEntriesByType('paint')) paint[e.name] = Math.round(e.startTime);
            const res = {};
            for (const r of performance.getEntriesByType('resource')) res[r.name.split('/').pop()] = Math.round(r.startTime);
            return {bootedAt: Math.round(performance.now()), paint, vendorStart: res['three.module.min.js'], mainStart: res['main.js'], worldStart: res['world.js']};
        }""")
        print(f"run{i+1}: bootedAt={m['bootedAt']}ms first-paint={m['paint'].get('first-paint')}ms vendorStart={m['vendorStart']}ms mainStart={m['mainStart']}ms worldStart={m['worldStart']}ms")
        rows.append(m)
        ctx.close()
    browser.close()

print("median bootedAt:", statistics.median([r['bootedAt'] for r in rows]), "ms")
print("median first-paint:", statistics.median([r['paint'].get('first-paint', 0) for r in rows]), "ms")
print("median vendorStart:", statistics.median([r['vendorStart'] for r in rows]), "ms")
