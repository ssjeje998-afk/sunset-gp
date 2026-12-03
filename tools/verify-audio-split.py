#!/usr/bin/env python3
"""verify-audio-split.py — headless checks for the music/SFX split.

1. __sound exposed; two gain buses exist after ensure().
2. Music off -> SFX bus live (engine gain > 0), music bus 0.
3. SFX off -> music bus live and the music timer keeps stepping.
4. M / N keys toggle music / SFX; HUD buttons show the state.
5. Both toggles persist across reload; old sunsetgp.muted migrates.
Writes PASS/FAIL lines; exit 0 only if all pass.
"""
import os, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell")

os.chdir(GAME)
httpd = ThreadingHTTPServer(("127.0.0.1", 8773), SimpleHTTPRequestHandler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()

from playwright.sync_api import sync_playwright

results = []
def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""))

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=CHROME, args=[
        "--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
    ctx = browser.new_context(viewport={"width": 1280, "height": 720})
    p = ctx.new_page()
    errs = []
    p.on("pageerror", lambda e: errs.append(str(e)))
    p.goto("http://127.0.0.1:8773/index.html")
    p.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=30000)
    p.wait_for_timeout(1500)

    check("sound exposed", p.evaluate("!!window.__sound"))
    check("HUD buttons present",
          p.evaluate("!![...document.querySelectorAll('button')].find(b=>b.textContent.includes('MUSIC')) && !!([...document.querySelectorAll('button')].find(b=>b.textContent.startsWith('SFX')))"))
    check("HUD buttons labelled ON by default",
          p.evaluate("[...document.querySelectorAll('button')].map(b=>b.textContent).filter(t=>t.includes('MUSIC')||t.startsWith('SFX')).join('|')") == "♪ MUSIC ON|SFX ON")

    # ensure() runs on any keydown; ArrowUp does not start a race.
    p.keyboard.press("ArrowUp")
    p.wait_for_timeout(800)
    st = p.evaluate("""() => { const s = window.__sound; return {
        ctx: !!s.ctx, musicGain: s.musicGain ? s.musicGain.gain.value : null,
        sfxGain: s.sfxGain ? s.sfxGain.gain.value : null,
        timer: s.musicTimer !== null, step: s.musicStep }; }""")
    check("buses exist after ensure", st["ctx"] and st["musicGain"] == 1 and st["sfxGain"] == 1, str(st))
    check("music timer running", st["timer"] and st["step"] > 0, f"step={st['step']}")

    # A: music off -> SFX still audible (engine gain > 0, sfx bus 1).
    p.evaluate("window.__sound.setMusicOn(false); window.__sound.setEngine(0.5, 1);")
    p.wait_for_timeout(300)
    a = p.evaluate("""() => { const s = window.__sound; return {
        musicOn: s.musicOn, musicGain: s.musicGain.gain.value,
        sfxGain: s.sfxGain.gain.value, engineGain: s.engineGain.gain.value,
        ls: localStorage.getItem('sunsetgp.music') }; }""")
    check("A music-off leaves SFX live",
          a["musicOn"] is False and a["musicGain"] == 0 and a["sfxGain"] == 1 and a["engineGain"] > 0 and a["ls"] == "0", str(a))

    # B: SFX off -> music bus live, music timer keeps stepping.
    step0 = p.evaluate("window.__sound.musicStep")
    p.evaluate("window.__sound.setMusicOn(true); window.__sound.setSfxOn(false); window.__sound.setEngine(0.5, 1);")
    stepped = False
    for _ in range(6):
        p.wait_for_timeout(500)
        if p.evaluate("window.__sound.musicStep") > step0:
            stepped = True
            break
    b = p.evaluate("""() => { const s = window.__sound; return {
        sfxOn: s.sfxOn, sfxGain: s.sfxGain.gain.value, engineGain: s.engineGain.gain.value,
        musicGain: s.musicGain.gain.value, timer: s.musicTimer !== null,
        step: s.musicStep, armed: s.nextNoteTime > s.ctx.currentTime,
        ctxState: s.ctx.state, ls: localStorage.getItem('sunsetgp.sfx') }; }""")
    check("B sfx-off leaves music playing",
          b["sfxOn"] is False and b["sfxGain"] == 0 and b["engineGain"] == 0
          and b["musicGain"] == 1 and b["timer"] and (stepped or b["armed"]) and b["ls"] == "0",
          f"step {step0}->{b['step']} stepped={stepped} {b}")

    # C: keyboard M toggles music, N toggles SFX; HUD labels follow.
    p.keyboard.press("KeyM")
    p.wait_for_timeout(200)
    p.keyboard.press("KeyN")
    p.wait_for_timeout(200)
    c = p.evaluate("""() => { const s = window.__sound; return {
        musicOn: s.musicOn, sfxOn: s.sfxOn,
        labels: [...document.querySelectorAll('button')].map(b=>b.textContent).filter(t=>t.includes('MUSIC')||t.startsWith('SFX')) }; }""")
    check("C M/N keys toggle + HUD follows",
          c["musicOn"] is False and c["sfxOn"] is True and c["labels"] == ["♪ MUSIC OFF", "SFX ON"], str(c))

    # D: persistence across reload (music off, sfx on). Fresh page in the
    # same context: same localStorage, no reload flake.
    p.close()
    p = ctx.new_page()
    p.goto("http://127.0.0.1:8773/index.html")
    p.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=30000)
    p.wait_for_timeout(1200)
    d = p.evaluate("""() => { const s = window.__sound; return {
        musicOn: s.musicOn, sfxOn: s.sfxOn,
        labels: [...document.querySelectorAll('button')].map(b=>b.textContent).filter(t=>t.includes('MUSIC')||t.startsWith('SFX')) }; }""")
    check("D toggles persist across reload",
          d["musicOn"] is False and d["sfxOn"] is True and d["labels"] == ["♪ MUSIC OFF", "SFX ON"], str(d))

    # E: HUD button click toggles back on.
    p.evaluate("[...document.querySelectorAll('button')].find(b=>b.textContent.includes('MUSIC')).click()")
    p.wait_for_timeout(200)
    e = p.evaluate("""() => ({ musicOn: window.__sound.musicOn,
        ls: localStorage.getItem('sunsetgp.music'),
        label: [...document.querySelectorAll('button')].find(b=>b.textContent.includes('MUSIC')).textContent })""")
    check("E HUD music button toggles on", e["musicOn"] is True and e["ls"] == "1" and e["label"] == "♪ MUSIC ON", str(e))

    # F: legacy sunsetgp.muted=1 migrates to both off, key removed.
    p.evaluate("localStorage.removeItem('sunsetgp.music'); localStorage.removeItem('sunsetgp.sfx'); localStorage.setItem('sunsetgp.muted','1');")
    p.close()
    p = ctx.new_page()
    p.goto("http://127.0.0.1:8773/index.html")
    p.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=30000)
    p.wait_for_timeout(800)
    f = p.evaluate("""() => ({ musicOn: window.__sound.musicOn, sfxOn: window.__sound.sfxOn,
        oldKey: localStorage.getItem('sunsetgp.muted'),
        labels: [...document.querySelectorAll('button')].map(b=>b.textContent).filter(t=>t.includes('MUSIC')||t.startsWith('SFX')) })""")
    check("F legacy muted migrates to both off",
          f["musicOn"] is False and f["sfxOn"] is False and f["oldKey"] is None
          and f["labels"] == ["♪ MUSIC OFF", "SFX OFF"], str(f))
    # leave a clean state for later runs
    p.evaluate("localStorage.removeItem('sunsetgp.music'); localStorage.removeItem('sunsetgp.sfx');")

    check("no page errors", not errs, "; ".join(errs))
    browser.close()

failed = [r for r in results if not r[1]]
print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
raise SystemExit(1 if failed else 0)
