"""probe-hfps-fresh.py — Phase B of verify-hfps on a FRESH page (not a same-page
re-navigation), to tell a game regression apart from the known same-page
re-navigation flake. Fresh browser context, goto ?auto=1&sim=3, wait for
window.__game (generous 90 s), click START, wait for lap 1 (up to 240 s)."""
import json, os, sys, threading, time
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

def serve(port):
    os.chdir(GAME)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), SimpleHTTPRequestHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd

def main():
    serve(8931)
    port = 8931
    base = f"http://127.0.0.1:{port}/index.html"
    from playwright.sync_api import sync_playwright
    t_start = time.monotonic()
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=find_chrome(),
                                     args=["--no-sandbox", "--use-gl=swiftshader",
                                           "--autoplay-policy=no-user-gesture-required"])
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        errs = []
        page.on("pageerror", lambda e: errs.append(str(e)))
        page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        page.goto(base + "?auto=1&sim=3")
        t0 = time.monotonic()
        try:
            page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=90000)
            print(f"title __game after {time.monotonic()-t0:.1f}s wall")
        except Exception as e:
            print(f"TIMEOUT waiting for __game after {time.monotonic()-t0:.1f}s: {e}")
            print("ERRORS:", errs or "none")
            browser.close()
            sys.exit(1)
        page.click("#startBtn")
        t0 = time.monotonic()
        lap1 = None
        while time.monotonic() - t0 < 240:
            s = page.evaluate("() => window.__game ? {lap: window.__game.lap, raceTime: window.__game.raceTime, scene: window.__game.scene, fps: window.__game.fps} : null")
            if s and s.get("lap") is not None and s["lap"] >= 1:
                lap1 = {"wall": round(time.monotonic() - t0, 1), **s}
                break
            page.wait_for_timeout(1000)
        print("lap1:", lap1)
        print("ERRORS:", errs or "none")
        print(f"total wall: {time.monotonic()-t_start:.1f}s")
        browser.close()
        sys.exit(0 if lap1 else 1)

if __name__ == "__main__":
    main()
