"""shoot-audio-off.py — one fresh-page shot of the title with MUSIC muted
via the M key: proves the merged build shows MUSIC OFF dimmed / SFX ON bright."""
import os, sys, threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
OUT = ROOT / "screenshots" / "final-round"
CHROME = os.path.expanduser("~/.cache/ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-linux64/chrome-headless-shell")
CHROME2 = os.path.expanduser("~/.cache/ms-playwright/chromium-1248/chrome-linux/chrome")

def find_chrome():
    for p in (CHROME, CHROME2):
        if os.path.exists(p):
            return p
    return None

os.chdir(GAME)
httpd = ThreadingHTTPServer(("127.0.0.1", 8773), SimpleHTTPRequestHandler)
threading.Thread(target=httpd.serve_forever, daemon=True).start()

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=find_chrome(),
                                 args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
    ctx = browser.new_context(viewport={"width": 1280, "height": 720})
    p = ctx.new_page()
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto("http://127.0.0.1:8773/index.html")
    p.wait_for_function("window.__game && window.__game.scene === 'title'", timeout=60000)
    p.wait_for_timeout(2000)
    p.keyboard.press("KeyM")  # music off
    p.wait_for_timeout(800)
    state = p.evaluate("""() => {
        const btns = [...document.querySelectorAll('button')];
        const mb = btns.find(b => b.textContent.includes('MUSIC'));
        const sb = btns.find(b => b.textContent.includes('SFX'));
        return {
            music: window.__sound.musicOn, sfx: window.__sound.sfxOn,
            musicLabel: mb && mb.textContent,
            sfxLabel: sb && sb.textContent,
            musicOp: mb && mb.style.opacity,
            sfxOp: sb && sb.style.opacity,
        };
    }""")
    print("state:", state)
    p.screenshot(path=str(OUT / "c6-audio-off.png"))
    print("errors:", errors or "none")
    browser.close()
print("shot saved:", OUT / "c6-audio-off.png")
