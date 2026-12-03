#!/usr/bin/env python3
"""coldstart.py — SUNSET GP 3D cold-start measurement (median of N runs).

Serves game/ on 127.0.0.1, then for each run opens a FRESH browser
context (cold cache, no service worker) and records, in ms since
navigation start:
  nav            navigationStart -> responseEnd of the HTML doc
  first_paint    first-paint entry
  fcp            first-contentful-paint entry
  title_visible  #title overlay laid out with non-zero size
  title_ready    window.__game exists and scene === 'title'
                 (module graph parsed + World built + handlers attached)
  first_frame    window.__dbg.frames >= 1 (first WebGL frame presented)
  glb_loaded     sportscar.glb resource responseEnd
Also dumps per-run resource timings (JS fetch+parse window) and
longtasks (main-thread blocks >50 ms) so the dominant cost is named
with numbers, not guesses.
Usage: python3 tools/coldstart.py [--runs N] [--url-path "?shot=..."]
Writes tools/coldstart-report.json.
"""
import argparse
import json
import os
import statistics
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
OUT = ROOT / "tools" / "coldstart-report.json"

CHROME = os.path.expanduser(
    "~/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell")
CHROME2 = os.path.expanduser(
    "~/.cache/ms-playwright/chromium-1248/chrome-linux/chrome")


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


INIT_SCRIPT = """
window.__lt = [];
try {
  new PerformanceObserver((l) => {
    for (const e of l.getEntries()) window.__lt.push([Math.round(e.startTime), Math.round(e.duration)]);
  }).observe({ type: 'longtask', buffered: true });
} catch (e) {}
"""

# Each milestone is waited on in order; the wall time when the wait
# returns is the milestone time (polling 50 ms, so +/-50 ms).
MILESTONES = [
    ("first_paint", "() => performance.getEntriesByType('paint').find(e => e.name === 'first-paint') ? true : false"),
    ("fcp", "() => performance.getEntriesByType('paint').find(e => e.name === 'first-contentful-paint') ? true : false"),
    ("title_visible", """() => {
        const el = document.getElementById('title');
        if (!el) return false;
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0 && getComputedStyle(el).visibility !== 'hidden';
    }"""),
    ("title_ready", "() => window.__game && window.__game.scene === 'title'"),
    ("first_frame", "() => window.__dbg && window.__dbg.frames >= 1"),
    ("glb_loaded", "() => performance.getEntriesByType('resource').some(r => r.name.includes('sportscar.glb') && r.responseEnd > 0)"),
]


def one_run(pw, exe, base, tag):
    browser = pw.chromium.launch(executable_path=exe, args=[
        "--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader",
        "--autoplay-policy=no-user-gesture-required"])
    ctx = browser.new_context(viewport={"width": 1280, "height": 720})
    page = ctx.new_page()
    page.add_init_script(INIT_SCRIPT)
    errors = []
    page.on("console", lambda m: errors.append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))
    t0 = time.time()
    page.goto(base, wait_until="commit")
    nav_t0 = time.time()
    res = {"tag": tag}
    for name, expr in MILESTONES:
        try:
            page.wait_for_function(expr, timeout=30000, polling=50)
            res[name] = round((time.time() - nav_t0) * 1000)
        except Exception:
            res[name] = None
    # In-page paint timings (relative to timeOrigin ~ navigation start)
    # and the resource / longtask breakdown.
    res["inpage"] = page.evaluate("""() => {
        const nav = performance.getEntriesByType('navigation')[0] || {};
        const paint = {};
        for (const e of performance.getEntriesByType('paint')) paint[e.name] = Math.round(e.startTime);
        const res = performance.getEntriesByType('resource').map(r => ({
            name: r.name.split('/').slice(-2).join('/'),
            start: Math.round(r.startTime), end: Math.round(r.responseEnd),
            dur: Math.round(r.duration), size: r.transferSize,
        }));
        return { navResponseEnd: Math.round(nav.responseEnd || 0), paint, resources: res,
                 longtasks: window.__lt || [] };
    }""")
    res["errors"] = errors
    # Interactivity probe: is the START button actually clickable now?
    res["start_clickable"] = page.evaluate("""() => {
        const b = document.getElementById('startBtn');
        const r = b.getBoundingClientRect();
        const el = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
        return el === b;
    }""")
    browser.close()
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--url-path", default="index.html")
    ap.add_argument("--port", type=int, default=8766)
    args = ap.parse_args()
    exe = find_chrome()
    if not exe:
        print("FAIL no chromium found")
        return 1
    serve(args.port)
    base = f"http://127.0.0.1:{args.port}/{args.url_path}"
    from playwright.sync_api import sync_playwright
    runs = []
    with sync_playwright() as pw:
        for i in range(args.runs):
            r = one_run(pw, exe, base, f"run{i+1}")
            runs.append(r)
            print(f"run{i+1}: " + " ".join(
                f"{k}={v}" for k, v in r.items()
                if k in ("first_paint", "fcp", "title_visible", "title_ready", "first_frame", "glb_loaded")))
    med = {}
    for k in ("first_paint", "fcp", "title_visible", "title_ready", "first_frame", "glb_loaded"):
        vals = [r[k] for r in runs if r[k] is not None]
        med[k] = round(statistics.median(vals)) if vals else None
    print("MEDIAN (ms since navigation):", json.dumps(med))
    for r in runs:
        print(f"--- {r['tag']} resources ---")
        for res in r["inpage"]["resources"]:
            print(f"  {res['name']}: start={res['start']} end={res['end']} dur={res['dur']} size={res['size']}")
        print(f"  paint (in-page): {r['inpage']['paint']} navResponseEnd={r['inpage']['navResponseEnd']}")
        print(f"  longtasks [start,dur]: {r['inpage']['longtasks']}")
        print(f"  start_clickable={r['start_clickable']} errors={r['errors'] or 'none'}")
    OUT.write_text(json.dumps({"median_ms": med, "runs": runs}, indent=2))
    print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
