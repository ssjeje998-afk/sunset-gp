#!/usr/bin/env python3
"""verify.py — SUNSET GP 3D browser verification with Playwright.

Serves game/ on 127.0.0.1, then:
  1. title screen loads, 0 console/page errors; measures START -> race time
  2. full 3-lap race on REAL keyboard input (hold ArrowUp) to results
     (low-fx flags + sim=2 keep the SwiftShader run near real time)
  3. staged shots (?shot=hairpin, ?shot=draft, ?shot=results) at full quality
  4. checks: 0 console errors, 0 page errors, 0 off-origin/failed requests,
     every screenshot <=256 KiB, 1280x720
Usage: python3 tools/verify.py [--skip-race]
"""
import argparse
import os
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

    def shot(page, name):
        p = SHOTS / name
        page.screenshot(path=str(p), type="jpeg", quality=82)
        size = p.stat().st_size
        print(f"  shot {name}: {size} bytes")
        assert size <= 256 * 1024, f"{name} over 256 KiB"
        return p

    def click_btn(page, selector):
        # page.click(selector) stalls ~20s in headless SwiftShader (its
        # stability polling fights the slow compositor); a raw mouse click
        # at the button's centre lands the same handler far faster.
        box = page.evaluate(
            f"(() => {{ const r = document.querySelector('{selector}').getBoundingClientRect();"
            " return [r.x + r.width / 2, r.y + r.height / 2]; })()")
        page.mouse.click(box[0], box[1])

    def wait_scene(page, scene_name, timeout_ms=8000):
        t0 = time.time()
        while time.time() - t0 < timeout_ms / 1000:
            if page.evaluate("window.__game && window.__game.scene") == scene_name:
                return True
            page.wait_for_timeout(200)
        return False

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=exe, args=[
            "--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader",
            "--autoplay-policy=no-user-gesture-required"])

        # ---- 1. title screen + START timing
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        arm(page, "title")
        page.goto("http://127.0.0.1:8765/index.html")
        page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=20000)
        page.wait_for_timeout(2000)
        shot(page, "2-title.jpg")
        print("PASS title screen loads")
        t0 = time.time()
        click_btn(page, "#startBtn")
        assert wait_scene(page, "race"), "race scene did not appear after START"
        wall_ms = (time.time() - t0) * 1000
        inpage_ms = page.evaluate("(window.__raceAt - window.__inputAt)")
        print(f"START -> race scene: wall {wall_ms:.0f} ms (headless input latency), "
              f"in-page handler->race {inpage_ms:.0f} ms")
        assert inpage_ms < 1000, f"START too slow in-page: {inpage_ms:.0f} ms"
        page.close()

        # ---- 2. full race on real keyboard input
        if not args.skip_race:
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            arm(page, "race")
            page.goto("http://127.0.0.1:8765/index.html?noaa=1&noshadow=1&sim=2")
            page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=20000)
            page.wait_for_timeout(1200)
            click_btn(page, "#startBtn")
            assert wait_scene(page, "race"), "race scene did not appear after START"
            page.keyboard.down("ArrowUp")
            t0 = time.time()
            result = None
            while time.time() - t0 < 300:
                state = page.evaluate("window.__game || {}")
                if state.get("scene") == "results":
                    result = state
                    break
                page.wait_for_timeout(1000)
            page.keyboard.up("ArrowUp")
            assert result is not None, "race did not reach results in 300s"
            print(f"PASS full 3-lap race on real keyboard: P{result.get('position')} "
                  f"total={result.get('totalTime'):.1f}s wall={time.time()-t0:.0f}s")
            page.wait_for_timeout(800)
            shot(page, "4-results.jpg")
            page.close()

        # ---- 3a. cover: mid-pack action in the hairpin, AI driving
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        arm(page, "cover")
        page.goto("http://127.0.0.1:8765/index.html?shot=hairpin&auto=1")
        page.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=20000)
        page.wait_for_timeout(9000)
        state = page.evaluate("window.__game || {}")
        print(f"  cover state: lap={state.get('lap')} pos={state.get('position')} "
              f"speed={state.get('speed')} raceTime={state.get('raceTime')}")
        shot(page, "1-cover.jpg")
        page.close()

        # ---- 3b. draft / nitro moment
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        arm(page, "draft")
        page.goto("http://127.0.0.1:8765/index.html?shot=draft&auto=1")
        page.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=20000)
        page.wait_for_timeout(6000)
        state = page.evaluate("window.__game || {}")
        print(f"  draft state: lap={state.get('lap')} pos={state.get('position')} "
              f"speed={state.get('speed')} raceTime={state.get('raceTime')}")
        shot(page, "3-draft.jpg")
        page.close()

        # ---- 3c. results (staged via a real headless sim)
        if args.skip_race:
            page = browser.new_page(viewport={"width": 1280, "height": 720})
            arm(page, "results")
            page.goto("http://127.0.0.1:8765/index.html?shot=results")
            page.wait_for_function("window.__game && window.__game.scene === 'results'", timeout=30000)
            page.wait_for_timeout(800)
            shot(page, "4-results.jpg")
            page.close()

        browser.close()

    print("ERRORS:", errors if errors else "none")
    print("FAILED REQ:", failed_reqs if failed_reqs else "none")
    assert not errors, f"console/page errors: {errors}"
    assert not failed_reqs, f"failed requests: {failed_reqs}"
    print("VERDICT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
