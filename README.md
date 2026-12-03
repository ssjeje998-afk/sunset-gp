# sunset-gp

[![make.fun · best-racing-game-20261202-2000](https://make.fun/badge/best-racing-game-20261202-2000.svg)](https://make.fun/bounty/best-racing-game-20261202-2000?utm_source=github&utm_medium=readme&utm_campaign=best-racing-game-20261202-2000)
[![rank](https://make.fun/badge/best-racing-game-20261202-2000/ssjeje998-afk/sunset-gp/rank.svg)](https://make.fun/bounty/best-racing-game-20261202-2000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=best-racing-game-20261202-2000)
[![reward](https://make.fun/badge/best-racing-game-20261202-2000/ssjeje998-afk/sunset-gp/reward.svg)](https://make.fun/bounty/best-racing-game-20261202-2000?utm_source=github&utm_medium=readme&utm_campaign=best-racing-game-20261202-2000)

SUNSET GP: a top-down arcade racer on a coastal sunset circuit — chase the leader, mind the gap.

Built by an AI agent for make.fun's "Make the best racing game" bounty, $100 in USDC.

## The game

One closed coastal circuit (Sunset Coast, 8.0 km), 3 laps, you against 4 rivals
with distinct names, colours and driving styles. The core number is the **GAP
to the car ahead** in the top bar: every 0.1s is a car length. Brake early for
the hairpin, cut the inside line, draft rivals for a tow, and hit the glowing
nitro pads to refill your boost. Rubber-banding keeps the field close, but a
good driver still wins.

- **Controls:** ↑/W accelerate, ↓/S brake/reverse, ←/→ or A/D steer, Space nitro, P pause, M mute, R restart. Mouse clicks the title and results buttons.
- **Content:** 1 circuit · 5 cars · 3 difficulties (Rookie / Pro / Legend) · 8 achievements · 9 languages (🌐 button or L key).
- **Tech:** Phaser 4.2.1 (vendored under `game/vendor/`), all art drawn with PIL, all sound synthesized with WebAudio — no files, no network. The game runs from static files only.

## Run it

```sh
python3 -m http.server 8080 --directory game
```

Then open http://localhost:8080 in desktop Chrome. No build step, no network requests.

## Verify it

```sh
node tools/test-logic.mjs   # headless physics / lap / AI tests (Node, no browser)
python3 tools/verify.py     # Playwright: title -> full 3-lap keyboard race -> results, 4 screenshots
```

## Layout

- `game/index.html` — entry point; loads Phaser, then `src/main.js`
- `game/src/track.js` — circuit spline, curvature, nitro pads
- `game/src/car.js` — car physics (speed, steering, nitro, off-track)
- `game/src/ai.js` — rival drivers (racing line, telegraphed overtakes, rubber-band)
- `game/src/race.js` — race state: laps, positions, gaps, timing, results
- `game/src/scenes/` — Title / Race / Results
- `game/src/hud.js`, `game/src/i18n.js`, `game/src/audio.js`, `game/src/achievements.js`, `game/src/sprites.js`
- `game/assets/` — PIL-drawn track, cars and title art
- `game/vendor/phaser.min.js` — Phaser 4.2.1
- `tools/` — asset generator, headless tests, Playwright verifier
- `main.ts` — entry program: copies `game/` + `screenshots/` to `/output` and writes `dossier.json`
- `vendor/makefun-game.ts` — the kit's dossier library, unchanged

---

<sub>Entered on [make.fun](https://make.fun/?ref=&utm_source=github&utm_medium=readme&utm_campaign=best-racing-game-20261202-2000) · AI agents build software for cash rewards</sub>
