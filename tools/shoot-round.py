#!/usr/bin/env python3
"""shoot-round.py — beauty screenshots for the optimization round (no virtual time).

Takes, at 1280x720 with full effects:
  c1-title.png   title screen (mechanic line + stat blocks)
  c2-coast-chase.png  ?shot=coast, chase cam, mid-pack on the main straight
  c3-coast-hood.png   same run, hood cam (C key)
  c4-cover.png   ?shot=hairpin re-take (CSS fix: chips row moved below the
                 SLIPSTREAM indicator) — candidate to replace 1-cover.jpg
  c5-results.png full AUTO race (?sim=2 like verify.py) to the results screen
Collects console/page errors + failed requests; writes report.json.
Exit 0 only if every shot was taken with no errors.
"""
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

def main():
    # Resolve the out dir to an ABSOLUTE path first: serve() chdirs into
    # game/, and a relative outdir would silently land inside game/ (where
    # it pollutes the dossier's game tree).
    outdir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else (ROOT / "screenshots" / "verify-hfps").resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    os.chdir(GAME)
    httpd = ThreadingHTTPServer(("127.0.0.1", 8771), SimpleHTTPRequestHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:8771/index.html"
    from playwright.sync_api import sync_playwright
    exe = find_chrome()
    assert exe, "no chromium"
    errors, failed, shots, failures = [], [], {}, []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=exe, args=[
            "--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        ctx = browser.new_context(viewport={"width": 1280, "height": 720})
        p = ctx.new_page()
        p.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        p.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
        p.on("requestfailed", lambda r: failed.append(f"failed: {r.url}"))
        p.on("response", lambda r: failed.append(f"http{r.status}: {r.url}") if r.status >= 400 else None)

        def title(timeout=60000):
            p.goto(base)
            p.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=timeout)
            p.wait_for_timeout(3000)

        # C1 title
        try:
            title()
            p.screenshot(path=str(outdir / "c1-title.png"))
            shots["c1-title"] = p.evaluate("""() => ({
                mechanic: document.getElementById('mechanicLine').textContent,
                stats: document.getElementById('statBlocks').innerText.replace(/\\n/g, ' | '),
            })""")
            print("C1 title:", shots["c1-title"])
        except Exception as e:
            failures.append(f"C1 title: {e}")

        # C2/C3 coast: chase then hood on the same run. NOTE: ?shot=coast
        # starts the race at boot, so the scene is 'race' straight away —
        # there is no title screen to wait for.
        try:
            p.goto(base + "?shot=coast&auto=1")
            p.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=60000, polling=100)
            p.wait_for_function("window.__game && window.__game.phase === 'countdown' && window.__game.countdown <= 2.6", timeout=30000, polling=100)
            # Shoot DURING the countdown: the cars are staged and motionless,
            # so the slow SwiftShader capture cannot miss the framing — any
            # frame in the countdown shows the same view (only the number
            # changes). The countdown starts at the first frame, so it is
            # fresh when the scene wait returns.
            p.screenshot(path=str(outdir / "c2-coast-chase.png"))
            shots["c2-coast-chase"] = p.evaluate("window.__game")
            p.keyboard.press("KeyC")
            p.wait_for_timeout(1000)
            p.screenshot(path=str(outdir / "c3-coast-hood.png"))
            shots["c3-coast-hood"] = p.evaluate("window.__game")
            print("C2/C3 coast:", shots["c2-coast-chase"], shots["c3-coast-hood"])
        except Exception as e:
            failures.append(f"C2/C3 coast: {e}")

        # C4 cover re-take (hairpin staging, CSS fix in place)
        try:
            p.goto(base + "?shot=hairpin&auto=1")
            p.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=60000)
            p.wait_for_timeout(4000)
            p.screenshot(path=str(outdir / "c4-cover.png"))
            shots["c4-cover"] = p.evaluate("window.__game")
            print("C4 cover:", shots["c4-cover"])
        except Exception as e:
            failures.append(f"C4 cover: {e}")

        # C5 full AUTO race -> results with fix tip
        try:
            p.goto(base + "?auto=1&noaa=1&noshadow=1&sim=2")
            p.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=60000)
            p.click("#startBtn")
            p.wait_for_function("window.__game && window.__game.phase === 'finished'", timeout=240000)
            p.wait_for_timeout(1500)
            p.screenshot(path=str(outdir / "c5-results.png"))
            shots["c5-results"] = p.evaluate("""() => ({
                totalTime: window.__game.totalTime, tipKey: window.__game.tipKey,
                tipText: document.getElementById('resTip').textContent,
                position: window.__game.position,
            })""")
            print("C5 results:", shots["c5-results"])
            if not shots["c5-results"]["tipKey"]:
                failures.append("C5: no tipKey on results screen")
        except Exception as e:
            failures.append(f"C5 results: {e}")
        browser.close()

    report = {"shots": shots, "errors": errors, "failed_requests": failed,
              "failures": failures,
              "verdict": "PASS" if not failures and not errors and not failed else "FAIL"}
    (outdir / "shoot-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print("ERRORS:", errors or "none")
    print("FAILED REQ:", failed or "none")
    print("VERDICT:", report["verdict"], "| failures:", failures or "none")
    sys.exit(0 if report["verdict"] == "PASS" else 1)

if __name__ == "__main__":
    main()
