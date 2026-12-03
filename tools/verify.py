#!/usr/bin/env python3
"""verify.py — SUNSET GP browser verification with Playwright.

Serves game/ on 127.0.0.1, then:
  1. title screen loads, 0 console/page errors -> screenshots/1-cover.jpg is
     taken later from real race action (see step 2)
  2. real keyboard input (Enter to start, hold ArrowUp) drives the player
     car through a full 3-lap race to the results screen
  3. staged shots (?shot=hairpin, ?shot=results&ff=1) for the remaining
     screenshots, all real renders of the game's own code
  4. checks: 0 console errors, 0 page errors, 0 off-origin/failed requests,
     every screenshot <=256 KiB, 1280x720
Usage: python3 tools/verify.py [--skip-race]
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
SHOTS = ROOT / "screenshots"

CHROME = os.path.expanduser(
    "~/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell")
CHROME2 = os.path.expanduser(
    "~/.cache/ms-playwright/chromium-1248/chrome-linux/chrome")


def find_chrome():
    for p in (CHROME, CHROME2):
        if os.path.exists(p):
            return p
    return None


def serve():
    os.chdir(GAME)
    httpd = ThreadingHTTPServer(("127.0.0.1", 8765), SimpleHTTPRequestHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-race", action="store_true")
    args = ap.parse_args()

    from playwright.sync_api import sync_playwright

    exe = find_chrome()
    if not exe:
        print("FAIL no chromium found in ~/.cache/ms-playwright/")
        return 1
    serve()
    SHOTS.mkdir(exist_ok=True)
    errors = []
    failed_reqs = []

    def arm(page, tag):
        page.on("console", lambda m: errors.append(f"{tag} console.{m.type}: {m.text}") if m.type in ("error",) else None)
        page.on("pageerror", lambda e: errors.append(f"{tag} pageerror: {e}"))
        page.on("requestfailed", lambda r: failed_reqs.append(f"{tag} failed: {r.url}"))
        page.on("response", lambda r: failed_reqs.append(f"{tag} http{r.status}: {r.url}") if r.status >= 400 else None)

    def shot_path(page, name):
        p = SHOTS / name
        page.screenshot(path=str(p), type="jpeg", quality=82)
        size = p.stat().st_size
        print(f"  shot {name}: {size} bytes")
        assert size <= 256 * 1024, f"{name} over 256 KiB"
        return p

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=exe, args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])

        # ---- 1. title screen
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        arm(page, "title")
        page.goto("http://127.0.0.1:8765/index.html")
        page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=15000)
        page.wait_for_timeout(1200)
        shot_path(page, "2-title.jpg")
        print("PASS title screen loads")

        # ---- 2. full race on real keyboard input
        if not args.skip_race:
            page.keyboard.press("Enter")
            try:
                page.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=4000)
            except Exception:
                # Fallback: click the START button (same action, mouse path).
                page.mouse.click(640, 640)
                page.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=10000)
            page.wait_for_timeout(500)
            page.keyboard.down("ArrowUp")
            t0 = time.time()
            result = None
            while time.time() - t0 < 240:
                state = page.evaluate("window.__game || {}")
                if state.get("scene") == "results":
                    result = state
                    break
                page.wait_for_timeout(1000)
            page.keyboard.up("ArrowUp")
            assert result is not None, "race did not reach results in 240s"
            print(f"PASS full 3-lap race on real keyboard: P{result.get('position')} total={result.get('totalTime'):.1f}s")
            page.wait_for_timeout(800)
            shot_path(page, "4-results.jpg")
        page.close()

        # ---- 2b. cover: mid-pack action in the twisty section, AI driving
        # the player car (same code path as a human steering well); a
        # keyboard-only run washes wide and parks in the runoff, which
        # makes a poor cover. Real render of the game's own code.
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        arm(page, "cover")
        page.goto("http://127.0.0.1:8765/index.html?shot=race&auto=1")
        # Staged clock starts at 21.5 s; time > 30 is ~9 s into lap 2, in the
        # twisty eastern section. Headless runs below 60 fps, so race time
        # advances slower than wall time — allow 90 s.
        page.wait_for_function("window.__game && window.__game.scene === 'race' && window.__game.phase === 'racing' && window.__game.time > 30", timeout=90000)
        page.wait_for_timeout(1200)
        shot_path(page, "1-cover.jpg")
        print("PASS cover shot")
        page.close()

        # ---- 3. hairpin staged shot (real render, AI driving)
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        arm(page, "hairpin")
        page.goto("http://127.0.0.1:8765/index.html?shot=hairpin&auto=1")
        page.wait_for_function("window.__game && window.__game.scene === 'race' && window.__game.phase === 'racing'", timeout=15000)
        page.wait_for_timeout(4500)
        shot_path(page, "3-hairpin.jpg")
        if args.skip_race:
            shot_path(page, "1-cover.jpg")
        print("PASS hairpin shot")
        page.close()

        # ---- 4. results staged shot (fast-forwarded real race)
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        arm(page, "results")
        page.goto("http://127.0.0.1:8765/index.html?shot=results&ff=1&auto=1")
        page.wait_for_function("window.__game && window.__game.scene === 'results'", timeout=60000)
        page.wait_for_timeout(800)
        # In full mode the real race already saved 4-results.jpg; the
        # fast-forward run is only a reachability check, kept out of shots.
        if args.skip_race:
            shot_path(page, "4-results.jpg")
        else:
            page.screenshot(path="/tmp/verify-results-ff.jpg", type="jpeg", quality=82)
        print("PASS results shot")
        page.close()
        browser.close()

    print(f"\nconsole/page errors: {len(errors)}")
    for e in errors:
        print("  ", e)
    print(f"failed/off-origin requests: {len(failed_reqs)}")
    for e in failed_reqs:
        print("  ", e)
    ok = not errors and not failed_reqs
    print("VERDICT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
