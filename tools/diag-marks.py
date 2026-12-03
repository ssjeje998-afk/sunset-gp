#!/usr/bin/env python3
"""diag-marks.py — read performance marks from an instrumented copy.

Serves a given game dir on 127.0.0.1:8767, opens a fresh context, waits
for title_ready + a few frames, then dumps performance marks, paint
entries and longtasks. Used once to split the cold-start block; the
instrumented copy lives in /tmp, never in the repo.
Usage: ~/workspace/.venv-pw/bin/python tools/diag-marks.py /tmp/cs-diag/game [--runs N]
"""
import json
import os
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

CHROME = os.path.expanduser(
    "~/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell")
CHROME2 = os.path.expanduser(
    "~/.cache/ms-playwright/chromium-1248/chrome-linux/chrome")


def main():
    game_dir = Path(sys.argv[1]).resolve()
    runs = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    os.chdir(game_dir)
    httpd = ThreadingHTTPServer(("127.0.0.1", 8767), SimpleHTTPRequestHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    from playwright.sync_api import sync_playwright
    exe = CHROME if os.path.exists(CHROME) else CHROME2
    with sync_playwright() as pw:
        for i in range(runs):
            browser = pw.chromium.launch(executable_path=exe, args=[
                "--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader",
                "--autoplay-policy=no-user-gesture-required"])
            page = browser.new_context(viewport={"width": 1280, "height": 720}).new_page()
            page.add_init_script("""
window.__lt = [];
try { new PerformanceObserver((l) => {
  for (const e of l.getEntries()) window.__lt.push([Math.round(e.startTime), Math.round(e.duration)]);
}).observe({ type: 'longtask', buffered: true }); } catch (e) {}
""")
            page.goto("http://127.0.0.1:8767/index.html", wait_until="commit")
            try:
                page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=30000)
                page.wait_for_function("window.__dbg && window.__dbg.frames >= 3", timeout=30000)
            except Exception as e:
                print(f"run{i+1}: TIMEOUT {e}")
            page.wait_for_timeout(500)
            data = page.evaluate("""() => ({
                marks: performance.getEntriesByType('mark').map(m => [m.name, Math.round(m.startTime)]),
                paint: performance.getEntriesByType('paint').map(e => [e.name, Math.round(e.startTime)]),
                longtasks: window.__lt || [],
                frames: window.__dbg ? window.__dbg.frames : null,
            })""")
            print(f"--- run{i+1} ---")
            print("marks:", json.dumps(data["marks"]))
            print("paint:", json.dumps(data["paint"]))
            print("longtasks:", json.dumps(data["longtasks"]))
            print("frames:", data["frames"])
            browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
