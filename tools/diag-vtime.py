#!/usr/bin/env python3
"""diag-vtime.py — diagnose why the virtual-time AUTO lap-1 run stalled.

Logs page state every 5 s wall: phase, countdown, raceTime, lap, position,
fpsEMA, rAF frames. If virtual time advances, raceTime/countdown must move;
if they sit still, virtual time froze (e.g. policy lost on navigation).
Run: python3 tools/diag-vtime.py [url-query] [wall-seconds]
Default: ?auto=1&sim=3 for 120 s.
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
    query = sys.argv[1] if len(sys.argv) > 1 else "?auto=1&sim=3"
    budget = int(sys.argv[2]) if len(sys.argv) > 2 else 120
    vbudget = int(sys.argv[3]) if len(sys.argv) > 3 else 600000
    policy = sys.argv[4] if len(sys.argv) > 4 else "pauseIfNetworkFetchesPending"
    os.chdir(GAME)
    httpd = ThreadingHTTPServer(("127.0.0.1", 8770), SimpleHTTPRequestHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    from playwright.sync_api import sync_playwright
    exe = find_chrome()
    assert exe, "no chromium"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=exe, args=[
            "--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        ctx = browser.new_context(viewport={"width": 320, "height": 180})
        page = ctx.new_page()
        page.on("console", lambda m: print("CONSOLE", m.type, m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: print("PAGEERROR", e))
        url = f"http://127.0.0.1:8770/index.html{query}"
        print("goto", url)
        page.goto(url)
        page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=30000)
        print("title reached")
        cdp = ctx.new_cdp_session(page)
        params = {"policy": policy}
        if vbudget > 0:
            params["budget"] = vbudget
        cdp.send("Emulation.setVirtualTimePolicy", params)
        print(f"virtual time policy set: {params}")
        page.click("#startBtn")
        print("START clicked")
        t0 = time.monotonic()
        last = None
        while time.monotonic() - t0 < budget:
            s = page.evaluate("""() => {
                const g = window.__game || {};
                return { scene: g.scene, phase: g.phase, countdown: g.countdown,
                    raceTime: g.raceTime, lap: g.lap, pos: g.position,
                    fps: g.fps, frames: (window.__dbg || {}).frames,
                    vnow: Math.round(performance.now()) };
            }""")
            mark = "" if s == last else "  <-- CHANGED"
            print(f"wall {time.monotonic()-t0:6.1f}s {s}{mark}")
            last = s
            if s.get("lap") is not None and s["lap"] >= 1:
                print("LAP 1 COMPLETE")
                break
            page.wait_for_timeout(5000)
        browser.close()

if __name__ == "__main__":
    main()
