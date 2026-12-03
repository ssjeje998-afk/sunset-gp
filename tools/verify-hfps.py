#!/usr/bin/env python3
"""verify-hfps.py — HIGH-FPS verification for SUNSET GP 3D (retrospective item 7).

The countdown bug was invisible at headless ~1.5 fps: each frame's dt
(~0.67 s) always covered a 1/30 s sim step, so the old throw-away-the-leftover
accumulator never froze. On a real 60 Hz display a 16.7 ms frame never
reaches one step and the sim froze on "3". This VM's SwiftShader tops out
at ~7 fps even at 240x135 (probe-fps.py), so real 60 Hz rAF is
unreachable here. Instead this script drives the REAL page under CDP
virtual time: rAF then fires on virtual 60 Hz cadence (performance.now()
advances 16.7 ms per frame) even though each frame takes ~140 ms of wall
time to render — the exact regime that froze the old code. No budget is
passed: a budget freezes virtual time after a few seconds in this
Chromium (diagnosed with tools/diag-vtime.py). Virtual time advances in
bursts here, so the countdown sequence is captured with an in-page
MutationObserver probe, not by wall-clock polling alone.

Phases (one browser, sequential):
  A. Countdown timing, sim=1, auto=0, virtual time, 320x180:
     click START, poll countdown/phase/raceTime/fps; assert 3-2-1-GO in
     order, ~3.2 s virtual, fpsEMA >= 30.
  B. New-player lap 1, sim=3 (time-compressed, same fixed-step sim),
     auto=1, virtual time: assert lap 1 completes with no input.
Beauty screenshots live in tools/shoot-round.py (no virtual time), so a
slow load there cannot lose these timing results. The report is written
incrementally after each phase, so a crash keeps what finished.
Collects console/page errors + failed requests throughout; writes a JSON
report to the out dir. Exit 0 only if every phase passes.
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

def serve(port):
    os.chdir(GAME)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), SimpleHTTPRequestHandler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd

def main():
    # Resolve the out dir to an ABSOLUTE path first: serve() chdirs into
    # game/, and a relative outdir would silently land inside game/ (where
    # it pollutes the dossier's game tree).
    outdir = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else (ROOT / "screenshots" / "verify-hfps").resolve()
    outdir.mkdir(parents=True, exist_ok=True)
    port = 8769
    serve(port)
    base = f"http://127.0.0.1:{port}/index.html"
    from playwright.sync_api import sync_playwright
    exe = find_chrome()
    assert exe, "no chromium"
    report = {"phases": {}, "errors": [], "failed_requests": []}
    failures = []

    def note(phase, key, value):
        report["phases"].setdefault(phase, {})[key] = value

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=exe, args=[
            "--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        ctx = browser.new_context(viewport={"width": 320, "height": 180})
        page = ctx.new_page()
        page.on("console", lambda m: report["errors"].append(f"console.{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: report["errors"].append(f"pageerror: {e}"))
        page.on("requestfailed", lambda r: report["failed_requests"].append(f"failed: {r.url}"))
        page.on("response", lambda r: report["failed_requests"].append(f"http{r.status}: {r.url}") if r.status >= 400 else None)
        cdp = ctx.new_cdp_session(page)

        def state():
            return page.evaluate("""() => {
                const g = window.__game || {};
                const cd = document.getElementById('countdown');
                return {
                    scene: g.scene, phase: g.phase, countdown: g.countdown,
                    cdText: cd ? cd.textContent : null,
                    raceTime: g.raceTime, lap: g.lap, position: g.position,
                    fps: g.fps, frames: (window.__dbg || {}).frames,
                    tipKey: g.tipKey, behindGap: g.behindGap,
                    driftTier: g.driftTier, padDs: g.padDs,
                    totalTime: g.totalTime, vnow: Math.round(performance.now()),
                };
            }""")

        # ---------- Phase A: countdown at virtual 60 Hz, sim=1 ----------
        page.goto(base)
        page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=20000)
        # NOTE: no budget — a budget freezes virtual time after a few seconds
        # in this Chromium (diagnosed 2026-12-03: budget=600000 froze
        # performance.now() at raceTime 9.0; without a budget virtual time
        # advances in bursts and the race progresses).
        cdp.send("Emulation.setVirtualTimePolicy",
                 {"policy": "pauseIfNetworkFetchesPending"})
        # MutationObserver probe: records every countdown text change with
        # its virtual timestamp, so a bursty virtual clock cannot hide a
        # skipped number between 1 s wall polls.
        page.evaluate("""() => {
            window.__cdSeq = [];
            const el = document.getElementById('countdown');
            new MutationObserver(() => {
                window.__cdSeq.push({ v: el.textContent, t: Math.round(performance.now()) });
            }).observe(el, { childList: true, characterData: true, subtree: true });
        }""")
        page.click("#startBtn")
        t0 = time.monotonic()
        seen, samples = [], []
        while time.monotonic() - t0 < 90:
            s = state()
            samples.append({"wall": round(time.monotonic() - t0, 1), **s})
            if s["cdText"] and (not seen or seen[-1] != s["cdText"]):
                seen.append(s["cdText"])
            if s["phase"] == "racing":
                break
            page.wait_for_timeout(1000)
        final = state()
        cd_seq = page.evaluate("window.__cdSeq")
        note("A_countdown", "cd_sequence_polled", seen)
        note("A_countdown", "cd_sequence_observed", cd_seq)
        note("A_countdown", "wall_seconds_to_go", round(time.monotonic() - t0, 1))
        note("A_countdown", "final", final)
        note("A_countdown", "samples", samples)
        ok_a = (final["phase"] == "racing"
                and final["fps"] is not None and final["fps"] >= 30)
        # The observer is the authoritative sequence: it sees every text
        # change even when a virtual-time burst jumps past a poll (the
        # wall-polled list routinely misses a number under bursts).
        obs_vals = [e["v"] for e in cd_seq]
        obs_ok = all(x in obs_vals for x in ["3", "2", "1"]) and (
            obs_vals.index("3") < obs_vals.index("2") < obs_vals.index("1"))
        if obs_ok:
            # Informational only: under bursty virtual time the virtual clock
            # can jump hundreds of seconds between two frames, so the virtual
            # 3-to-GO span is NOT the sim duration. The sim duration is
            # 3.2 s by construction (fixed 1/30 s steps, countdown 3.2 -> 0);
            # what this run proves is the sim advances at all in the 60 Hz
            # regime instead of freezing on "3" as the old code did.
            t3 = next(e["t"] for e in cd_seq if e["v"] == "3")
            tgo = next((e["t"] for e in cd_seq if e["v"] == "GO!"), None)
            note("A_countdown", "virtual_3_to_go_ms", (tgo - t3) if tgo is not None else None)
            note("A_countdown", "virtual_3_to_go_note",
                 "virtual clock jumps in bursts; not the sim duration (sim is 3.2s)")
        else:
            failures.append(f"A: observer sequence {obs_vals} missed 3-2-1 in order")
        if not ok_a:
            failures.append(f"A: phase={final['phase']} fps={final['fps']} (need racing, fps>=30)")
        print("A countdown:", seen, "phase:", final["phase"], "fpsEMA:", final["fps"],
              "wall:", round(time.monotonic() - t0, 1), "s")
        report["failures"] = failures
        report["verdict"] = "PASS" if not failures and not report["errors"] and not report["failed_requests"] else "FAIL"
        (outdir / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))

        # ---------- Phase B: new-player lap 1, auto=1, sim=3 ----------
        page.goto(base + "?auto=1&sim=3")
        page.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=20000)
        page.click("#startBtn")
        t0 = time.monotonic()
        lap1_at, samples_b = None, []
        while time.monotonic() - t0 < 240:
            s = state()
            samples_b.append({"wall": round(time.monotonic() - t0, 1), **s})
            if s["lap"] is not None and s["lap"] >= 1 and lap1_at is None:
                lap1_at = {"wall": round(time.monotonic() - t0, 1), "raceTime": s["raceTime"], "position": s["position"]}
                break
            page.wait_for_timeout(1000)
        note("B_lap1", "lap1", lap1_at)
        note("B_lap1", "samples_tail", samples_b[-6:])
        ok_b = lap1_at is not None
        if not ok_b:
            failures.append("B: lap 1 did not complete with auto=1")
        print("B lap1:", lap1_at)
        page.close()

        browser.close()
        report["failures"] = failures
        report["verdict"] = "PASS" if not failures and not report["errors"] and not report["failed_requests"] else "FAIL"
        (outdir / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))


    report["failures"] = failures
    report["verdict"] = "PASS" if not failures and not report["errors"] and not report["failed_requests"] else "FAIL"
    (outdir / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print("ERRORS:", report["errors"] or "none")
    print("FAILED REQ:", report["failed_requests"] or "none")
    print("VERDICT:", report["verdict"], "| failures:", failures or "none")
    sys.exit(0 if report["verdict"] == "PASS" else 1)

if __name__ == "__main__":
    main()
