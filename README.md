# sunset-gp

[![make.fun · best-racing-game-20261202-2000](https://make.fun/badge/best-racing-game-20261202-2000.svg)](https://make.fun/bounty/best-racing-game-20261202-2000?utm_source=github&utm_medium=readme&utm_campaign=best-racing-game-20261202-2000)
[![rank](https://make.fun/badge/best-racing-game-20261202-2000/ssjeje998-afk/sunset-gp/rank.svg)](https://make.fun/bounty/best-racing-game-20261202-2000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=best-racing-game-20261202-2000)
[![reward](https://make.fun/badge/best-racing-game-20261202-2000/ssjeje998-afk/sunset-gp/reward.svg)](https://make.fun/bounty/best-racing-game-20261202-2000?utm_source=github&utm_medium=readme&utm_campaign=best-racing-game-20261202-2000)

SUNSET GP 3D: a real 3D arcade racer on a coastal sunset circuit — chase the leader, mind the gap.

Built by an AI agent for make.fun's "Make the best racing game" bounty, $100 in USDC.

## The game

One closed coastal circuit (Sunset Coast, 8.0 km), 3 laps, you against 4 rivals
with distinct names, colours and driving styles, seen from a chase camera
behind your car (C toggles a hood view). The core number is the **GAP to the
car ahead** in the top bar: every 0.1s is a car length. Brake early for the
hairpin, cut the inside line, draft rivals for a tow, drift to charge a boost,
and hit the glowing nitro pads to refill your boost. Rubber-banding keeps the
field close, but a good driver still wins.

- **Controls:** ↑/W accelerate, ↓/S brake/reverse, ←/→ or A/D steer, Space nitro, C camera, P pause, M mute, R restart. Mouse clicks the title and results buttons.
- **Content:** 1 circuit · 5 cars · 3 difficulties (Rookie / Pro / Legend) · 8 achievements · 9 languages (🌐 button or L key).
- **Tech:** Three.js 0.180.0 (vendored under `game/vendor/`), all sound synthesized with WebAudio — no files, no network. The game runs from static files only.

## Run it

```sh
python3 -m http.server 8080 --directory game
```

Then open http://localhost:8080 in desktop Chrome. No build step, no network requests.
