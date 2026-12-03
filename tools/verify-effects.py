#!/usr/bin/env python3
"""verify-effects.py — KartRider round verification for SUNSET GP.

Serves game/ on 127.0.0.1, then with Playwright:
  1. START -> race screen timing (mouse click AND Enter), must be < 1000 ms
     (black-screen fix must not regress); screenshot right at the switch.
  2. Wiggle-drive (hold ArrowUp, alternate steer) to force drift: capture the
     drift meter mid-charge and the moment a drift boost fires.
  3. Hold SPACE at speed: capture nitro flames + zoom/shake feel.
  4. Opportunistically capture drafting (wind streaks + DRAFT indicator) and
     an overtake pop while the field shuffles.
Screenshots go to ../kart-round-shots/ (NOT the dossier screenshots/).
Checks: 0 console/page errors, 0 failed/off-origin requests.
Usage: python3 tools/verify-effects.py
"""
import os
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
SHOTS = ROOT.parent / "kart-round-shots"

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
    httpd = ThreadingHTTPServer(("127.0.0.1", 8766), SimpleHTTPRequestHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def main():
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
        print(f"  shot {name}: {p.stat().st_size} bytes")
        return p

    def state(page):
        return page.evaluate("window.__game || {}")

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=exe, args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])

        # ---- 1. START timing, mouse click
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        arm(page, "timing-click")
        page.goto("http://127.0.0.1:8766/index.html")
        page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=15000)
        page.wait_for_timeout(2500)  # let the title screen preload track.png
        t0 = time.time()
        page.mouse.click(640, 640)
        page.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=10000, polling=10)
        t_click = (time.time() - t0) * 1000
        shot(page, "start-click.jpg")
        print(f"  mouse START -> race: {t_click:.0f} ms")
        assert t_click < 1000, f"START regression: {t_click:.0f} ms"
        page.close()

        # ---- 1b. START timing, Enter key
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        arm(page, "timing-enter")
        page.goto("http://127.0.0.1:8766/index.html")
        page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=15000)
        page.wait_for_timeout(2500)
        t0 = time.time()
        page.keyboard.press("Enter")
        page.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=10000, polling=10)
        t_enter = (time.time() - t0) * 1000
        print(f"  Enter START -> race: {t_enter:.0f} ms")
        assert t_enter < 1000, f"START regression: {t_enter:.0f} ms"

        # ---- 2-4. wiggle-drive: force drift, nitro, drafting, overtakes
        page.wait_for_function("window.__game && window.__game.phase === 'racing'", timeout=15000)
        page.keyboard.down("ArrowUp")
        got = {"drift_meter": False, "boost": False, "nitro": False, "draft": False, "overtake": False}
        prev_pos = None
        t_start = time.time()
        steer = "ArrowLeft"
        last_switch = time.time()
        nitro_until = 0
        while time.time() - t_start < 150:
            st = state(page)
            if st.get("scene") != "race":
                break
            if st.get("phase") != "racing":
                page.wait_for_timeout(200)
                continue
            # steer wiggle: alternate every ~350 ms to hold a drift
            if time.time() - last_switch > 0.35:
                page.keyboard.up(steer)
                steer = "ArrowRight" if steer == "ArrowLeft" else "ArrowLeft"
                page.keyboard.down(steer)
                last_switch = time.time()
            # drift meter mid-charge
            if not got["drift_meter"] and st.get("drift", 0) > 0.5:
                shot(page, "drift-meter.jpg")
                got["drift_meter"] = True
                print(f"  drift meter at {st.get('drift')} (t={time.time() - t_start:.0f}s)")
            # drift boost firing
            if not got["boost"] and st.get("boost", 0) > 0:
                shot(page, "drift-boost.jpg")
                got["boost"] = True
                print(f"  DRIFT BOOST fired (t={time.time() - t_start:.0f}s)")
            # nitro: hold SPACE for 2 s once up to speed
            if not got["nitro"] and st.get("speed", 0) > 200 and time.time() > nitro_until:
                page.keyboard.down("Space")
                nitro_until = time.time() + 2.0
                page.wait_for_timeout(700)
                st2 = state(page)
                if st2.get("nitro"):
                    shot(page, "nitro.jpg")
                    got["nitro"] = True
                    print("  nitro flames captured")
                page.keyboard.up("Space")
                nitro_until = time.time() + 8.0
            # drafting
            if not got["draft"] and st.get("drafting"):
                page.wait_for_timeout(400)
                shot(page, "draft.jpg")
                got["draft"] = True
                print("  drafting captured (wind streaks + DRAFT indicator)")
            # overtake: position improves
            pos = st.get("pos")
            if prev_pos is not None and pos is not None and pos < prev_pos and not got["overtake"]:
                page.wait_for_timeout(250)
                shot(page, "overtake.jpg")
                got["overtake"] = True
                print(f"  overtake captured: P{prev_pos} -> P{pos}")
            if pos is not None:
                prev_pos = pos
            if all(got.values()):
                break
            page.wait_for_timeout(150)
        page.keyboard.up("ArrowUp")
        try:
            page.keyboard.up(steer)
        except Exception:
            pass
        print("  captured:", {k: v for k, v in got.items()})
        missing = [k for k, v in got.items() if not v]
        if missing:
            print(f"  NOTE not captured in this run: {missing}")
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
