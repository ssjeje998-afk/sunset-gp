#!/usr/bin/env python3
"""Probe rAF rate (fps) of the 3D game at several viewport sizes.

The countdown bug hid because headless SwiftShader ran at ~1.5 fps: each
frame's dt (~0.67 s) always covered a 1/30 s sim step, so the old
throw-away-the-leftover accumulator never froze. On a real 60 Hz display a
16.7 ms frame never reaches one step and the sim froze. This probe finds
the smallest viewport that still pushes rAF above 30 fps, so the real
high-FPS verification can run in that regime.
"""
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
    os.chdir(GAME)
    httpd = ThreadingHTTPServer(("127.0.0.1", 8768), SimpleHTTPRequestHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    from playwright.sync_api import sync_playwright
    exe = find_chrome()
    assert exe, "no chromium"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=exe, args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        for (w, h) in [(1280, 720), (640, 360), (480, 270), (320, 180), (240, 135)]:
            page = browser.new_page(viewport={"width": w, "height": h})
            page.goto("http://127.0.0.1:8768/index.html")
            page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=20000)
            page.wait_for_timeout(1000)
            f0 = page.evaluate("window.__dbg.frames")
            t0 = time.monotonic()
            page.wait_for_timeout(5000)
            f1 = page.evaluate("window.__dbg.frames")
            t1 = time.monotonic()
            print(f"{w}x{h}: {(f1-f0)/(t1-t0):.1f} fps  (frames {f0}->{f1})")
            page.close()
        browser.close()

if __name__ == "__main__":
    main()
