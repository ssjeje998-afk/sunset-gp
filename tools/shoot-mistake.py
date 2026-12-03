#!/usr/bin/env python3
"""shoot-mistake.py — capture the AI-mistake beat on camera.

Loads ?shot=mistake&auto=1 (hairpin staging + a staged 4 s barrier-clip
mistake on the lead rival at GO), polls window.__game.mistakeActive,
and screenshots the moment the rival runs wide with sparks:
  m1-mistake.png  the burst frame (toast + sparks + car off the line)
  m2-mistake-wide.png  ~1 s later, car deep in the runoff, still sparking
Also records window.__game.mistakes (the race's mistake log).
Exit 0 only if mistakeActive fired and both shots were taken clean.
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
    outdir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else (ROOT / "screenshots" / "verify-hfps").resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    os.chdir(GAME)
    httpd = ThreadingHTTPServer(("127.0.0.1", 8772), SimpleHTTPRequestHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:8772/index.html"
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

        try:
            p.goto(base + "?shot=mistake&auto=1")
            p.wait_for_function("window.__game && window.__game.scene === 'race'", timeout=60000)
            # The staged mistake fires at GO (~3.2 s countdown); poll for
            # the active flag. The burst + toast are on the first frames,
            # so shoot the moment the flag appears.
            p.wait_for_function("window.__game && window.__game.mistakeActive === true", timeout=30000, polling=100)
            # State FIRST: the SwiftShader capture takes seconds of race
            # time, so a post-shot evaluate would see the mistake over.
            # The toast text is read from the DOM too — it fades after
            # 1.8 s, before the frame lands, but its text stays in the
            # element, so this proves the named toast fired.
            shots["m1-mistake"] = p.evaluate("""() => ({
                ...window.__game,
                toast: document.getElementById('toast').textContent,
            })""")
            p.screenshot(path=str(outdir / "m1-mistake.png"))
            print("M1 mistake burst:", shots["m1-mistake"])
            # ~1 s later the car is deep in the runoff, still sparking.
            p.wait_for_timeout(1000)
            shots["m2-mistake-wide"] = p.evaluate("window.__game")
            p.screenshot(path=str(outdir / "m2-mistake-wide.png"))
            print("M2 mistake wide:", shots["m2-mistake-wide"])
            if not shots["m1-mistake"].get("mistakeActive"):
                failures.append("M1: mistakeActive was false at capture")
        except Exception as e:
            failures.append(f"mistake shot: {e}")
        browser.close()

    report = {"shots": shots, "errors": errors, "failed_requests": failed,
              "failures": failures,
              "verdict": "PASS" if not failures and not errors and not failed else "FAIL"}
    (outdir / "shoot-mistake-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print("ERRORS:", errors or "none")
    print("FAILED REQ:", failed or "none")
    print("VERDICT:", report["verdict"], "| failures:", failures or "none")
    sys.exit(0 if report["verdict"] == "PASS" else 1)

if __name__ == "__main__":
    main()
