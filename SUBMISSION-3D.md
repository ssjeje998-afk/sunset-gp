# SUNSET GP 3D — make.fun racing bounty rebuild record

- **Game:** SUNSET GP 3D — real 3D arcade racer (Three.js 0.180.0, vendored)
- **Bounty:** Make the best racing game, slug `best-racing-game-20261202-2000`, $100, FREE entry
- **Deadline:** Dec 4, 2026, 04:00 Beijing. (2D kart version already submitted 2026-12-03 ~14:31 as the safety net, submission 01a23a96-f319-71b4-8c3f-b66c12007c24, claim AF-X3T5Y-SPZ55-3XEXW-9C2QB; this 3D build replaces it if the parent submits it.)
- **Directory:** `~/workspace/makefun-racing-game/sunset-gp-3d/` (new; the 2D `sunset-gp/` directory was NOT touched)
- **Playtest:** https://ssjeje998-afk.github.io/starforge-playtest/racing/ (commit `351c43757002c074686fc904352b0c70fc1e209e`, difficulty round 2026-12-03 ~17:20; 3D files verified HTTP 200 with byte-exact sizes: index 13,709 B, main.js 15,753 B, world.js 44,240 B, race.js 14,131 B, ai.js 9,747 B, sportscar.glb 255,556 B; served files contain the new markers — sportscar.glb, lighthouse, `_orbitPose`, `snapOrbit`, `flashCar`, `pickupPop`, `flashNitro`, `_rateSuffix`, `PAD_HALF_LEN`, `winnerAvg`, `passTarget`, band; `kart.glb` 404)
- **Tracked item:** `goal_4ce51c2acccf` ("赛车游戏赏金")

## What was rebuilt (same game, new renderer)

- Same Sunset Coast circuit spline, same race rules, same rivals (Mara Voss / Kenji Arai / Lena Cruz / Dario Fontaine), same systems (nitro, slipstream, drift boost, 3 laps, Rookie/Pro/Legend, 8 achievements, 9 languages, procedural WebAudio, localStorage bests). Pure-math modules (`track.js`, `car.js`, `race.js`, `ai.js`, `audio.js`, `achievements.js`, `i18n.js`) copied verbatim from the 2D build — same game, our own code.
- Fresh 3D rendering (`src/world.js`, `src/hud.js`, `src/main.js`): road ribbon mesh from the spline (asphalt + red/white curbs + dashed centre line + checkered start line), low-poly box cars with driver helmets, chase camera behind/above the player car looking ahead down the road (C toggles a hood/first-person view), sunset lighting (warm directional + hemisphere, 1024px shadows following the player), gradient sky + sun + drifting clouds, sea + beach to the south, palms, barriers, grandstand with crowd, start gantry, glowing nitro pads, drift smoke, nitro flames, speed lines, screen shake + FOV kick on boost, overtake/drift/lap toasts, countdown GO flash, corner minimap (2D canvas overlay, top-right), DOM HUD (LAP/POS/GAP/SPEED/NITRO + tower).
- Three.js 0.180.0 vendored as `game/vendor/three.module.min.js` + `game/vendor/three.core.min.js` (the min build imports the core file; both under `vendor/`, zero external requests, offline).

## Verification (all in this repo)

- Headless logic tests: `node tools/test-logic.mjs` — **32 passed, 0 failed** (same suite as 2D).
- Browser playtest: `python3 tools/verify.py` (Playwright + headless Chromium, game served on 127.0.0.1) — **VERDICT: PASS** (two full runs)
  - Title loads; full 3-lap race on **real keyboard input** (hold ArrowUp, no steering assist): **P5, 71.0 s** — identical to the 2D keyboard-only run.
  - **0 console errors, 0 page errors, 0 off-origin/failed requests.**
  - START → race scene: **193 ms / 754 ms in-page** (handler → race scene; the world is preloaded during the title screen — no black screen; the ~5–10 s wall time is headless-SwiftShader input-dispatch latency, not the game).
  - 4 screenshots, each ≤256 KiB, 1280×720, all verified by eye: `1-cover.jpg` (P3 under the start gantry, crossing the checkered line, two rivals ahead, SLIPSTREAM!, sun low ahead), `2-title.jpg` (orbit flyover behind the panel), `3-draft.jpg` (three cars bunched in a corner, SLIPSTREAM!, 221 km/h), `4-results.jpg` (real results P5, 1:11.033, "You were 5.0s from 1st").
  - Hood cam (C) and pause (P) verified separately, 0 errors.
- Dossier: `MAKEFUN_OUTPUT_DIR=out node main.ts` — builds cleanly, dossier **672,384 bytes** (< 1.5 MiB), text **107,684 bytes** (< 163,840) with **NO cut marker**, sha256 `9a8ad39399b9622fbef0781a3ecbc8123bae83f56a3f81cdb2aabf030f20bb0c`, 11 source files, 2 vendored files. **Determinism verified: two runs byte-identical.**
- `game/` total 826,837 bytes, 13 files — well inside the 48 MiB / 993-file caps.

## Bugs found during verification (all fixed)

1. `three.module.min.js` (0.180) imports `./three.core.min.js` — vendored both files; the single-file assumption 404'd on first load.
2. Headless SwiftShader advances the rAF clock ~1/14th of wall time, so race time ran ~1/20th speed. Fixed with wall-clock dt + fixed 1/30 s substeps (up to 16×SIM per frame) — the sim now tracks real time at any render fps; on a real GPU it runs at 60 fps.
3. Chase camera lagged ~40 units behind at low fps (clamped-dt lerp) so the player car left the frame. Fixed by driving the camera follow with wall-clock dt — camera now tracks within ~1 unit.
4. `page.click(selector)` stalls ~23 s in headless SwiftShader (stability polling vs slow compositor); verifier uses a raw mouse click at the button's centre instead.
5. A frozen speed-line streak read as a 1 px glitch line in still screenshots. Speed lines now spawn only at the extreme screen edges, fade faster, and the overlay canvas is cleared on title/results.

## Headless performance note (environment, not the game)

SwiftShader software rendering on this VM runs the 3D scene at ~1.5 fps at 1280×720 with shadows/AA (~3 fps without, ~8 fps at half pixel ratio). The game itself is light (a few thousand triangles, 2 lights) and runs at 60 fps on any real GPU. The verifier uses `?noaa=1&noshadow=1&sim=2` for the long race run only; screenshots are taken at full quality.

## Fix round (2026-12-03 ~15:00–15:30, after the user's playtest)

Two user-reported problems, fixed in `sunset-gp-3d/` (test repo only; submission repo untouched).

### 1. Countdown freeze — ROOT CAUSE + FIX

- **Symptom:** on the user's Mac Chrome the game sat on the countdown "3" forever; the 3D scene rendered but nothing moved.
- **Root cause (verified, not guessed):** in `game/src/main.js` `loop()`, the fixed-substep budget was a fresh local each frame and leftover time was discarded: `let budget = Math.min(0.5, rawDt) * SIM; while (budget >= step ...) stepRace(step)` with `step = 1/30`. At >30 fps a 16.7 ms frame never reaches one 1/30 s step, so `race.update()` NEVER ran — countdown stuck at 3.2 (display "3"), speed 0, race never started, while the render loop kept running (so the scene looked alive but frozen). Headless SwiftShader (~1.5 fps) gives huge budgets, which is why verification passed and hid the bug.
- **Proof:** Node simulation of the exact scheduling code (`/tmp/sim_sched.mjs`): BUGGY at 60 fps → 0.00 s sim in 6 s wall; at 120 fps → 0.00 s; at 30 fps → 6.00 s. Playwright real-browser runs (`/tmp/repro_freeze.py`, tiny viewport + `?noaa=1&noshadow=1&pr=0.5/0.1`) at ~25–46 fps showed the sim running at only 0.44–0.7× real time (raceTime 3.5 s in 8 s wall before the fix).
- **Fix:** persistent accumulator in `main.js`: `let simAcc = 0;` — `simAcc += Math.min(0.5, rawDt) * SIM; while (simAcc >= step && n < 16*SIM) { stepRace(step); simAcc -= step; } if (n >= 16*SIM) simAcc = 0;` (spiral-of-death guard). **Verified after fix:** same repro run — raceTime 6.0 s in 8 s wall (was 3.5 s), countdown 3→2→1→GO, phase racing, car moving, 0 errors. Node sim with the fix: 6.00 s at 30/60/120 fps.
- **No regression:** assets still preload on the title screen (black-screen fix intact); START → race 193/754 ms in the 3D coordinator's verify run.

### 2. Blender kart + map improvements

- **Tool:** Blender 4.0.2 (free, open source, installed via apt on this VM — `apt-get update` + `apt-get install -y blender` through the egress proxy). Driven by its Python API (bpy) with a script written from scratch: `tools/make_kart.py`.
- **The kart (our own original model, no download, no copied asset):** low-poly open-wheel kart built from Blender primitives only (boxes, cylinders, spheres, torus, bmesh-tapered nose): beveled body tub, tapered nose, cockpit recess, side pods, racing stripe, shark-fin engine cover, diffuser + 3 fins, driver (torso, helmet + visor, steering wheel + column, seat), front wing + endplates, rear wing + endplates + struts, exhausts, headlights, mirrors; 4 wheels (tyre + hub + 5 spokes, joined per wheel) with `SteerFL`/`SteerFR` pivot empties and a `Body` group for roll/pitch; material `Paint` recoloured per car. Forward +X, up +Z in Blender (→ +X forward, +Y up in glTF), origin at ground centre, ~4.6 m long, ~2.0 m wide, wheel radius 0.42. Exported to `game/assets/kart.glb` (224,504 bytes, 36 meshes, 49 nodes).
- **Integration (`game/src/world.js`):** `GLTFLoader` vendored (`game/vendor/three-addons/loaders/GLTFLoader.js` + `../utils/BufferGeometryUtils.js`, from the three npm package — library code, not game code). The GLB loads in the background while the title screen shows; cars built before it arrives use the box-car fallback and are swapped in place once it lands (`_swapToKart`). Per-car paint: the clone's `Paint` material is replaced with a per-car instance in the car's colour; `Body`/`SteerFL`/`SteerFR`/wheel groups are wired into `userData` exactly like the box car, so `syncCar` (roll/pitch, steering, wheel spin about the axle) works unchanged. Wheel spin axis verified empirically: the wheel Group's world bbox is [0.84, 0.84, 0.38] — thinnest axis Z = axle. Box car kept as the fallback if the GLB fails to load.
- **Two bugs found and fixed in-round:** (a) spokes poked 0.09 below the tyre (bbox min y −0.08) — shortened to length 0.50 centred at radius 0.15 (outer end 0.40 < 0.42 tyre radius); (b) `world.js` imported GLTFLoader from `./vendor/...` (resolves to `src/vendor/`, 404, whole game failed to boot) — corrected to `../vendor/...`. Also note: the GLB's multi-material wheel exports as a Group of 2 meshes (not a single Mesh) — the probe code and the integration handle Group wheels.
- **Map (same round, `world.js` only, no new assets):** rubbered-in racing line (translucent dark band down the road centre, under the dashed line), 3 distant islands on the sea horizon (green cones + sand rims), orange caps on the barriers. No physics/track/AI/lap changes.
- **Dossier safety (verified):** the dossier only inlines source files (`.html/.js/.mjs/.css/.glsl/.vert/.frag/.wgsl/.json` under `game/`, not under `vendor/`, not `*.min.js`); the `.glb` is listed as an asset and never inlined — the text cap is safe. Rebuilt dossier: **677,614 bytes, text 112,812 bytes (< 163,840), no cut marker, two runs byte-identical** (sha256 `0d428414d910fcb0b1c88068350065654681554f9b1758883d6d8b5cfbb1c283`).
- **Verification (this round):** logic tests `node tools/test-logic.mjs` **32/32**; Playwright smoke run — countdown advances, car moves on keyboard, 0 console/page errors, 0 off-origin requests; new-kart screenshots (chase + hood) verified by eye — the kart reads as a proper open-wheeler in both views, per-car colours work (orange player, teal Mara, purple Kenji).
- **Full verification (this round, after the map work):** `python3 tools/verify.py` **VERDICT: PASS** — title loads; START → race in-page 178 ms (black-screen fix intact); full 3-lap race on real keyboard **P5, 71.0 s** (identical to the pre-fix run — physics unchanged); **0 console/page errors, 0 off-origin/failed requests**; kart.glb + GLTFLoader + BufferGeometryUtils all served 200. 4 screenshots (1-cover LAP 2/3 with SLIPSTREAM!, 2-title, 3-draft three karts bunched + DRIFT BOOST, 4-results) all ≤256 KiB, verified by eye — new karts, racing line, orange barrier caps all read.
- **Test repo:** pushed to `ssjeje998-afk/starforge-playtest`, `racing/` replaced, commit **`63f6644a22ee88b462b83a9624bff9dd3e3bcdb1`**; Pages verified HTTP 200 with byte-exact sizes (index 10,593 B, world.js 34,799 B, main.js 13,612 B, kart.glb 224,504 B, GLTFLoader.js 114,739 B; world.js has GLTFLoader/_swapToKart/kart.glb markers, main.js has simAcc). Playtest: https://ssjeje998-afk.github.io/starforge-playtest/racing/
- **Time check at completion:** ~15:35 Beijing, ~12.5 hours left to the Dec 4, 04:00 deadline. The 3D version is ready for the parent to submit (replacing the 2D safety net).

## Optimization round (2026-12-03, retrospective checklist §6 — 10 items)

Applied the retrospective's racing checklist to the 3D build (test repo only; submission repo untouched; physics/track/AI/lap logic unchanged).

1. **Title mechanic line:** bold gold one-liner under the tagline — "Draft behind rivals, boost on the straights." (12 Chinese chars: 跟车尾流加速，直道开氮气). `game/index.html` `#mechanicLine`, `hud.js renderTitle()`.
2. **Top-bar value chips:** a `#boostRow` under the top bar shows the next action's value before the player acts — `DRIFT x1–x3` (from `car.js driftTier()`), `NITRO READY — SPACE` or `NITRO PAD +25 · {d}m` (from `race.js nextPadDs()`), `DRAFT +8% — CLOSE IN` when a rival is within tow range. Row moved to `top: 138px` after the first screenshots showed it overlapping the `SLIPSTREAM!` indicator (78px) — the garbled text was visible in the old cover shot.
3. **Title content numbers as big colour blocks:** 1 TRACK · 5 CARS · 3 DIFFICULTIES · 8 ACHIEVEMENTS · 9 LANGUAGES · 4 SKILLS (`#statBlocks`, built in `renderTitle()` from i18n keys).
4. **Results fix tip:** one concrete tip from the run's telemetry via `race.js pickTip()` — priority hairpin loss > off-track time > contacts > draft use > lap consistency, else a default. Shown as `💡 TIP — …` on the results screen (`hud.js showResults()`, `resTip`). Telemetry is bookkeeping only (hairpin-zone crossings, off-track time) and never touches the physics.
5. **Nearest threat:** `BEHIND` pill in the top bar from `race.js gapToBehind()` — "+0.5s" (or "—" in last place).
6. **New-player check:** verified by the high-FPS run (item 7) — AUTO lap 1 completes with no input.
7. **HIGH-FPS RE-VERIFICATION (the important one):** new script `tools/verify-hfps.py` (CDP virtual time — see below). Countdown `3-2-1-GO` in order at fpsEMA 48, lap 1 completes.
8. **Cover "sunset coast" check:** see the cover decision below.
9. **Submittable state:** dossier builds clean (see below), no cut marker, no stray files in `game/`.
10. **Place check:** reported honestly below — the first coast staging did not show the sea (see the fix).

### Changes by file

- `game/src/car.js`: `driftTier(charge, boostT)` (x0–x3); `resolveContact` no longer counts — counting moved to race.js (see the contacts fix below).
- `game/src/race.js`: `pickTip(stats)`, `gapToBehind(car)`, `nextPadDs(car)`, `hairpinS` (tightest-curvature point), per-car `offTrackTime` / `zoneEnter` / `zoneTimes` telemetry, `results.tipStats`; contacts now count distinct bumps only (first touch; `_touching` set) — see below.
- `game/src/hud.js`: `showResults()` tip line (`resTip`, `tipKey` on results); `renderTitle()` mechanic line + stat blocks; `update()` BEHIND pill + boost chips; `setLabels()` for `lblBehind`.
- `game/src/i18n.js`: 19 new keys × 9 languages (`mechanic`, `behind`, `statTrack/Cars/Diff/Ach/Lang/Skills`, `tip` + 6 `tip*`, `nitroReady`, `padAhead`, `draftNear`, `drafting`) + exported `I18N_KEYS` for the parity test.
- `game/index.html`: `#mechanicLine`, `#statBlocks`, `#lblBehind`/`#hudBehind`, `#boostRow` + 3 chips, `#resTip`, CSS for all of them.
- `game/src/main.js`: `?shot=coast` staging (west straight, heading south toward the sea — see below); `window.__game` gains `tipKey`, `behindGap`, `driftTier`, `padDs`, `padCount`.
- `tools/test-logic.mjs`: 55 checks (was 32) — drift tiers, gap-to-behind (incl. null in last), next-pad distance, all 6 tip branches + priority, tipStats on a full staged race, i18n parity (9 languages × 61 keys), mechanic line ≤15 chars, distinct-bump counting (30-step rub = 1 bump; separate + re-touch = 2).
- `tools/verify-hfps.py` (new), `tools/shoot-round.py` (new), `tools/diag-vtime.py` (diagnostic), `tools/probe-fps.py` (probe). Python Playwright now lives in `~/workspace/.venv-pw` (the VM restart wiped the system-wide install; browsers still in `~/.cache/ms-playwright`).

### Contacts counting fix (found by this round's own results screenshot)

- The first results screenshot said "You bumped rivals 70 times". `resolveContact` incremented `contacts++` on every substep while two cars overlapped (30/s), so 70 was ~2–3 sustained rubs, not 70 bumps — and the `contacts >= 3` tip threshold fired on any graze.
- Fix: `race.js` counts a bump once, on first touch (`_touching` set per pair; cleared on separation); the `contact` event (shake/thud) is gated the same way. Push-apart physics unchanged.
- After the fix the same AUTO race reports 60 distinct bumps — honest, but it exposes pre-existing AI behaviour: the AI follows the racing line with no traffic avoidance, so it grinds along the car ahead while passing (the player is P1 pace and catches slower rivals). Not fixed here — out of scope (AI logic unchanged per the round's rules) and a human player steers around. The keyboard-only race (the dossier's results shot) shows the off-track tip instead (contacts low).

### High-FPS verification (item 7) — how it was done, and what it found

- **The problem:** this VM's SwiftShader tops out at ~7 fps even at 240×135 (`tools/probe-fps.py`: 1280×720 → 1.5 fps, 640×360 → 3.0, 320×180 → 5.9, 240×135 → 7.0). Real 60 Hz rAF is unreachable here, so "it works headless" could hide the countdown bug again.
- **The method:** CDP virtual time (`Emulation.setVirtualTimePolicy`, `pauseIfNetworkFetchesPending`, NO budget — a budget freezes `performance.now()` after a few seconds in this Chromium, diagnosed with `tools/diag-vtime.py`). Under virtual time rAF fires on a virtual 60 Hz cadence (`performance.now()` advances ~16.7 ms/frame) while each frame still takes ~140 ms of wall time to render — the exact regime that froze the old code. A MutationObserver probe on `#countdown` records every displayed number with its virtual timestamp, because the virtual clock advances in bursts and wall-clock polling can miss a number.
- **Results (`tools/verify-hfps.py`, VERDICT: PASS, 0 console/page errors, 0 failed requests):**
  - Countdown: observer saw `3 → 2 → 1 → GO!` in order; phase `countdown → racing`; fpsEMA 48 (the game sees ~50 fps — the regime the old bug froze in); wall 3.2 s. (The virtual 3-to-GO span reads ~513 s — the virtual clock jumps in bursts and is not a stopwatch; the sim duration is 3.2 s by construction, fixed 1/30 s steps.)
  - New-player lap 1 (`?auto=1&sim=3`, no input): lap 1 complete at raceTime 22.2 s, P1; behindGap 0.57 s and driftTier 3 observed live mid-race.
  - Full `tools/verify.py` re-run after all changes: **VERDICT: PASS** — title loads; full 3-lap race on real keyboard P5, 71.0 s (unchanged — physics untouched); 0 console/page errors, 0 off-origin/failed requests.
- **Environment note:** the runtime restarted mid-round (killed one diagnostic run with no output) and wiped the system-wide Playwright install (`/usr/local` is ephemeral); reinstalled into `~/workspace/.venv-pw` (persistent). The game files were unaffected.

### Cover decision (items 8 + 10)

- First coast staging (`s=350`, main straight) looked east, so the sea sat 90° off-axis and never entered the frame — the shot read "desert sunset circuit", not "sunset coast" (reported honestly; the shot is kept in `screenshots/verify-hfps/c2-coast-chase.png` from the first attempt).
- Root cause, measured: the sea plane sits ~120 world units south of the southernmost track point, and the chase cam looks forward along the track — the sea is only in frame when the car heads south. The west straight (s≈6200–6900) heads south (heading ~80–100°); the east side heads north.
- Fix: `?shot=coast` now stages the field at s=6450 on the west straight, driving south toward the beach, sea, islands and the sunset ahead-left. Two capture-timing lessons: at 1.5 fps the field leaves the straight in ~2 s of race time, and `wait_for_function` on rAF polling notices the GO seconds late — the final shots are taken DURING the countdown (cars staged and motionless, so the slow capture cannot miss the framing), with 100 ms timer polling. New coast shots: `c2-coast-chase.png` / `c3-coast-hood.png` (see the shoot report).
- Cover: **the west-straight coast shot is the cover** (`screenshots/1-cover.jpg`, 160,972 bytes, from `screenshots/verify-hfps/c2-coast-chase.png`). The chase cam looks south down the road at the beach, the island on the horizon and the sunset ahead-left, with the clean HUD (SLIPSTREAM! + NITRO READY chip, no overlap) and 3 karts. Honest note: the sea itself is a thin band — the island + sunset palette carry the "coast" reading; the water does not pop from the low chase cam. The gantry shot (`c4-cover.png`) is kept as a fallback; it reads "sunset race" strongly but has no coast in it. The hood coast shot (`c3-coast-hood.png`) verifies the C view on the same run.

### Dossier (after all changes)

- `MAKEFUN_OUTPUT_DIR=out node main.ts` — dossier **785,484 bytes** (< 1.5 MiB), text **130,800 bytes** (< 163,840) with **NO cut marker**, 11 source files, 4 images (1-cover = coast shot, 2-title, 3-draft, 4-results). **Determinism verified: two fresh builds byte-identical** (sha256 `0e1962ffe64c895dfba5d40825e790489d20d78969a9b103e62af3d9a58e0954`). Note: the first determinism check "differed" only because `cpSync` does not clean stale files in `out/` — a stray `game/screenshots/verify-hfps/report.json` (written by the first hfps run through a relative outdir after `serve()` chdirs into `game/`) had been copied into `out2/`; the file was removed from `game/` and both scripts now resolve the out dir to an absolute path before serving.
- **Logic tests: 55/55.** **verify.py: PASS (final re-run after the contacts fix: P5 71.0 s, 0 errors). verify-hfps.py: PASS. shoot-round.py: PASS.**
- **Test repo:** pushed to `ssjeje998-afk/starforge-playtest`, `racing/` replaced, commit **`0827339c3939c9e08d234555fcce63a5868962da`** (kept 103 entries, dropped 23 under `racing/`); Pages verified HTTP 200 with byte-exact sizes + new-feature markers (see the Playtest line at the top). Playtest: https://ssjeje998-afk.github.io/starforge-playtest/racing/
- **Time check at completion:** ~16:30 Beijing, ~11.5 hours left to the Dec 4, 04:00 deadline. The 3D version is ready for the user to test once and the parent to submit (replacing the 2D safety net).

## Difficulty round — user playtest feedback 2026-12-03 ~16:32 (go slow, polish; quality first)

User played the checklist version on his Mac and reported: (1) difficulty far too low — after 2 laps he had caught and LAPPED the car ahead; (2) nitro-pad pickup feel bad ("那个吃感觉也不行"); (3) cars should be sports cars, cooler ("跑车那种，炫酷一点"); (4) are the visuals fully optimized / were the winner-study techniques applied? Direction update 16:35: DO NOT RUSH — go slow, go deep, polish; the 2D safety net is already submitted so nothing is at risk. This round worked in `sunset-gp-3d/` only; submission repo untouched.

### 1. Difficulty — the pace problem was two bugs, not just slow numbers

- Baseline probe (AI brain driving the player = competent-player proxy): brain won P1 on all difficulties. Instrumenting the probe found **avoidance NEVER ran** — the old telegraph re-armed in the same frame it expired (`if (telegraph <= 0) telegraph = 0.4` ran before the commit check), so 0 commits in a whole race, telegraph > 0 on ~3400 of 3694 steps. Fixed with a real countdown; commit fires in the frame it expires.
- Second bug: clearing the commit when "nobody is ahead" is wrong — that is true while ALONGSIDE the car being passed. Commit now tied to `passTarget` until that car is 60 px behind, 4 s fallback timer. `passTarget: null` added to `createCar`.
- Third iteration: a tight rubber band (500 px, 0.92/1.08) compressed the field into a permanent 5-car scrum and contacts exploded (player 81 → 768 bumps/race). Loosened band to 2500 px, then to **1800 px** (~5 s) — anti-lap insurance, not a leash.
- Added: pass side-selection (preferred side toward centre; check clear space within 220 px ahead, else other side, else wait 1.2 s in draft); don't-ram rule (lift off behind a slower car in-lane, sit in its draft); personal-space lateral repulsion (±55, within 130 ds / 70 dd); target line clamped to ±80.
- `DIFFICULTY` (`game/src/ai.js`): rookie `{aiPace 0.88, aiMax 380, playerMax 380, band 0.96/1.04}`; pro `{1.02, aiMax 405, playerMax 395, band 0.95/1.05}`; legend `{1.07, aiMax 418, playerMax 410, band 0.93/1.06}`. AI baseMax is now `diff.aiMax` (was hardcoded 380). AI nitro threshold 85 → 60, allowed when car ahead > 120 ds. RIVALS skills tightened: Mara 0.97 → 0.98, Lena 0.94 → 0.97 (spread 0.97–1.0; Kenji 1.0, Dario 0.99).
- **The probe itself was lying (found late in the round, fixed):** the first probe drove a shadow COPY of the player (brain's `avoidSide`/`telegraph` lived on the copy, so the car itself never avoided) at 1/60 s steps — it measured a different game. The faithful probe drives the REAL player object at the game's 1/30 s steps, exactly like `?auto=1`. `tools/test-logic.mjs` was rewritten to the faithful driver.
- **Contacts were a physics bug, not just traffic:** `resolveContact` shoved cars 14 px/substep apart (28 px total) and the faster car lost 40% of the speed gap per substep — every touch became a ~10 Hz touch-separate-retouch cycle (the distinct-bump counter saw each re-touch as a new bump) and the outside car got flung into the runoff (d=110). Gentle now: 4 px/substep per car, faster car keeps 85% of the speed gap. A sustained rub is one bump; rubbing still costs speed.
- **The start was the pile-up:** 77 of 129 contact events happened in the first 10 s (two-per-row grid, rows 70 px apart, all five cars inside each other's contact range at the green light). Staggered single-file grid, rows 120 px apart (pole, −120, −240, −360, −480) — first-10 s contacts dropped to 0.
- **A measurement bug inflated the tail gaps 3x:** results-screen gaps for unfinished cars used a hardcoded `/140` divisor (a leftover from the 2D game, where cars ran ~140 px/s; here they run ~430–470). A real 2.6 s gap printed as 8.0 s. Now divides by the winner's average speed (`winner.progress / winner.finishTime`); finished cars use their exact time gap. Same fix for `gapToFirst`.
- **Final faithful-probe numbers (AUTO = perfect driver; a human holding full throttle is cap-limited, so faster than AUTO on Rookie, slower on Pro/Legend):** rookie P2 +0.0 s, front 3 within 0.6 s, spread 3.4 s, player 45 bumps; **pro P2 +0.1 s, front 3 within 0.4 s, spread 2.6 s, player 27 bumps**; legend P1 +0.0 s, front 3 within 0.2 s, spread 2.0 s, player 51 bumps. Nobody is lapped anywhere. Browser AUTO (C5) matches: **P2, 56.6 s, 18 bumps** (was 62).
- `tools/test-logic.mjs`: 55 → **77 checks, all passing** — per-difficulty position bands (rookie P1–P2, pro P1–P2, legend P1–P3), gap < 2 s, spread < 4 s (legend < 3 s), no rival a lap down, contacts < 80 (legend < 100); pad-zone boundary tests; avoidance commit test.

### 2. Sports car — Blender GT, built from primitives

- `tools/make_sportscar.py` (Blender 4.0.2, primitives only, same conventions as `make_kart.py`): low wide GT, ~4.9 long, roofline ~1.0, long sculpted hood, set-back glass canopy + paint roof panel, centre stripes, hood vents, splitter/skirts/diffuser, GT wing on struts, full-width LED bar front, full-width red taillight bar rear, cyan neon underglow, mirrors, exhausts. Wheels r 0.42, hub 0.30, 5 spokes + rim-lip torus on the OUTBOARD face (centred spokes would hide inside the solid tyre).
- `game/assets/sportscar.glb` (255,556 bytes): 40 objects, all named nodes present (Body, WheelFL/FR/RL/RR, SteerFL/FR), bbox 5.17 × 2.42 × 1.28, every mesh has a real material, nothing below ground. `world.js` loads it (`kartTemplate` → `carTemplate`); `kart.glb` deleted from the game tree (kept in git history and `bundle-kart.tar.gz`); box-car fallback kept.
- Title preview: `toTitle()` parks 5 cars on the grid via a staging `RaceState`.

### 3. Pickup feel — the pad's glow IS the pickup zone

- `track.js` exports `PAD_HALF_LEN = 34`, `PAD_HALF_WID = 60`; `race.js` uses them; `world.js` pad mesh sized exactly to the zone (5.44 × 9.6 world units) with chevron canvas texture (emissiveMap), glow sprite 13 × 7, additive light-beam sprite (3.5 × 9), per-pad pulse phase (`i * 1.3`).
- `hud.js`: `popup()` floating "+25 NITRO" (CSS `#pickupPop` + `popRise` keyframes), `flashNitro()` (nitro bar glow), gap-rate tracking (`_rateSuffix`: ▼/▲ + x.x/s, cyan = good, #ff8a8a = bad; GAP shrinking good unless leading; BEHIND shrinking bad), reset in `showRace()`.
- `main.js`: pad event → `sound.pad()` + popup + `flashNitro()` + `kickFov(5)` + `world.flashCar(ev.car)` + shake(0.15); drift-boost event → popup + `flashCar` + `kickFov(10)` + shake(0.4). `audio.js` `pad()`: three rising notes (660/990/1320) + `nitro()` whoosh.
- `world.js` `flashCar()` sets `flashT = 0.45`; decay in `update()` on `rawDt` (wall time) with emissive = the paint's OWN colour, intensity `(flashT/0.45) * 1.1` — this fixed two bugs found in screenshots: a cyan flash on orange paint added to white (car blew out to white), and render-dt decay stretched the flash to ~6 s wall time headless.
- No new i18n keys (popup "+25 NITRO" is language-neutral; drift-boost uses existing `t('driftBoost')`), so 9-language parity still passes.

### 4. Visuals — lighthouse, sea, title showcase, camera lean

- Sea moved closer: ground plane 560×380 @ z=96 → 560×280 @ z=46 (ends z=186); beach 560×18 @ z=195, y=−0.1; sea 560×260 @ z=334, y=−0.05. Islands unchanged (z 350–420). Palm exclusion z > 235 → z > 165.
- Lighthouse at (30, 195) on the beach at the south end of the west straight: rock cone base, 3 stacked cylinders (white/red/white), gallery, glass lamp room, emissive lamp sphere, cone roof, ~26 tall; rotating beam group (two opposite cones, apex at lamp, additive, opacity 0.13, `rotation.y += dt * 0.45`). Verified in a paused west-straight shot: red-and-white tower + sweeping beam read clearly, sea band on the horizon.
- Camera lean (`_leanLook`, `wrapDelta`): look target biased toward nearest rival ahead within 260 ds, max 1.6 (chase) / 0.9 (hood) world units, fading with distance.
- **Title showcase (three iterations, all found by screenshots, not by reasoning):** (a) the old centred panel + full-screen dim hid the parked cars entirely — panel moved to the LEFT (`#title` flex-start, horizontal gradient dim, max-width 620 px) so the right half is open 3D; (b) the orbit camera lerped in from its spawn (90,20,130) at 1.2/s and at low frame rates never caught the orbit before it passed the grid — added `world.snapOrbit()` (resets `orbitT = 0`, snaps camera to the orbit start) called from `toTitle()`; (c) even snapped, the road was centred and the cars hid behind the panel — `_orbitPose` now shifts the look point 120 px LEFT of the road so the road and grid cars sit in the open right half; showcase ramp extended 300 → 600 px so the camera stays low/close (side 60, height 6) longer. Final title shot: teal Mara large in the foreground, orange player car on the checkered start line, both clearly sports cars.
- Results-screen layering fix: `hud.update()` now gates the transient chips/indicators (`chipDrift`, `chipNitro`, `chipDraft`, `driftWrap`, `draftInd`, `offTrackInd`) on `!race.results` — a stale "NITRO READY" chip used to show through the results panel.

### Verification (this round, after all changes)

- **Logic tests: 77/77** (`node tools/test-logic.mjs`).
- **shoot-round.py: PASS** (`screenshots/verify-final/`): title (cars visible), chase, hood, cover, results AUTO **P2, 56.6 s, 18 bumps**; 0 console/page errors, 0 failed requests.
- **verify.py: PASS** — title loads; full 3-lap race on real keyboard **P5, 72.2 s** (was 71.0 s — the AI pace increase; the no-steering keyboard driver is P5 as before); 0 console/page errors, 0 failed requests.
- **verify-hfps.py: PASS** — countdown observed `3 → 1 → GO!` in order (the `2` was between polls; phase `countdown → racing`, fpsEMA 47); lap 1 complete at raceTime 19.7 s, P2; 0 errors.
- **Dossier:** `MAKEFUN_OUTPUT_DIR=out/dossier-a node main.ts` — **790,377 bytes**, text **152,465** (< 163,840, under by 11,375) with **NO cut marker** (text ends cleanly with the complete audio.js source). **Two fresh builds byte-identical** (`out/dossier-a` vs `out/dossier-b`, `diff -r` clean). Dossier game tree includes `sportscar.glb`, no `kart.glb`.
- **Test repo:** pushed to `ssjeje998-afk/starforge-playtest`, `racing/` replaced, commit **`351c43757002c074686fc904352b0c70fc1e209e`** (kept 103 entries, dropped 23 under `racing/`); Pages verified HTTP 200 with byte-exact sizes for index/main/world/race/ai/sportscar.glb + new-feature markers (sportscar.glb, lighthouse, `_orbitPose`, `snapOrbit`, `flashCar`, `pickupPop`, `flashNitro`, `_rateSuffix`, `PAD_HALF_LEN`, `winnerAvg`, `passTarget`, band) and `kart.glb` 404. Playtest: https://ssjeje998-afk.github.io/starforge-playtest/racing/
- **Time check at completion:** ~17:20 Beijing, ~10.5 hours left to the Dec 4, 04:00 deadline. The 3D version is ready for the user to test once and the parent to submit (replacing the 2D safety net).

## Chase-pressure + mistake-beat round (2026-12-03, user feedback 17:33 + 17:34)

User feedback: "还是跟得不够紧" — AI doesn't follow closely enough; when the player drives fast, trailing AI must catch up, occasionally overtake for urgency, but NOT fully run away. Then: the AI CAN overtake — and then it should "accidentally" clip a barrier, drop back, and the player re-passes — a lead-change loop (AI passes → AI errs → player re-passes).

### 1. Chase pressure — rubber-band vs the PLAYER (`ai.js`, `race.js`)

- `chaseMultiplier(gapSec, diff)`: behind the player it gains pace (full boost at 3+ s back), ahead it eases (full ease at 1.5+ s ahead). DIFFICULTY: rookie ±0.05, pro ±0.08, legend ±0.10 (replaces the old ±2500 px band, which only rescued a rival a lap down and never made the field feel close). Bounded by construction; smoothed in `aiInput` at ~0.8/s into `car.chaseBoost`; applies to the target AND the straight-line cap (`race.js` passes `diff.aiMax * car.chaseBoost` to `stepCar`) — a car at its cap cannot go faster on target alone. The player never gets it (guard is `isPlayer`; the AUTO player brain also runs through `aiInput`).
- Fairness rules from the previous round kept: overtake side selection, no-ramming while drafting, personal-space repulsion, staggered starts. An AI never rams the player to get past.

### 2. Mistake beat — organic barrier clips (`ai.js`, `car.js`, `race.js`, `main.js`, `world.js`, `i18n.js`)

- Per corner-entry rising edge (|curvature| > 0.0012, v > 250), deterministic hash `mistakeRoll(seed, floor(s/200), lap)` — no RNG state, same race replays identically. `mistakeChance`: base 0.06, +0.07 when the rival is 0–2.0 s ahead of the player, ×1.5 while chaseBoost > 1.05, cap 0.20; never mid-pass, never during a mistake, 8 s cooldown. On trigger: `mistakeT = 1.5`, `mistakeSide = sign(curvature)`, target ×0.65, line override `mistakeSide * 150` (past HALF_WIDTH 95 into the runoff, stepCar scrubs speed), no pass attempts, no nitro. Fires for every AI car, against each other too — not a handout aimed at the player.
- Visible feedback: `main.js` `mistake` event branch — HUD toast `t('mistake', {name})` ("Mara clipped the barrier!", 9 languages), `world.flashCar`, `world.burstSparks` (6 sparks), `sound.thud()`, shake if the car is just ahead of the player. `world.js` `_spawnSpark`/`burstSparks` reuse the flame pool (2.5× scale, hot yellow 0xffc93e, 0.25–0.4 s life, after the first screenshots showed the sparks too small to read at chase-cam distance); `update()` spawns a spark every frame while `mistakeT > 0 && offTrack`, so the mistake stays visible for its whole duration.
- `race.js` records every mistake `{name, time, lap, s, aheadOfPlayer}` and samples the player's position every substep into `leadChanges` / `playerOvertakes` / `aiOvertakesPlayer` / `maxAiLead` (in `results.raceStats`). Sampling starts at race.time > 3: at the green light the un-armed back markers carry progress ≈ 7900 while the player sits at ~0, so they sort "ahead" for the first second — that phantom P5 drop inflated lead changes and maxAiLead (56.4 s) before the gate.
- Bugs the tests caught: (1) `mistakeChance` cooldown used `lastMistakeAt || -999` — a mistake at time 0 is falsy, so the 8 s cooldown never applied then; now `??`. (2) Three comment-trim edits glued the following code line onto the comment (`inCornerNow`, `drifting`, nitro-pad `for` loop) — caught by the test suite + a grep audit; rule for later rounds: never let a comment edit eat the trailing newline.
- `?shot=mistake` staging (`main.js`): hairpin layout, lead rival pre-placed wide (d=±130), player 500 px behind (a 180 px gap let the player pass before the slow capture landed), staged 8 s mistake at GO with `mistakeTarget = 0.85` (real mistakes use 0.65) so the rival stays ahead for the whole capture. `tools/shoot-mistake.py` polls `mistakeActive` and reads the toast text from the DOM (it fades in 1.8 s, before the frame lands).

### 3. Dossier text budget — the round nearly broke it

- The game code grew ~11 KB this round; the dossier text hit **163,806/163,840 with a cut marker** (4,991 bytes of source left out). Fixed by trimming ~5,500 bytes of comments across ai/race/world/main/car/hud/track/index.html (behaviour untouched, dates and design rationale kept). Final: text **163,630** (< 163,840, **210 spare, NO cut marker**), two builds byte-identical. Warning for later rounds: the budget is now essentially full — any further code addition needs a matching comment trim, or the dossier truncates.

### Verification (this round, after all changes)

- **Logic tests: 116/116** (`node tools/test-logic.mjs`, was 77) — new: `chaseMultiplier` unit tests (0, ±small, ±huge gaps bounded), smooth-ramp test, `mistakeRoll` determinism/range, `mistakeChance` bounds (0 for player/mid-pass/cooldown, ahead-of-player boost, ≤0.20 cap), mistake integration (forced mistake → car runs wide to d=149, v 261 vs control 469, control stays on road), AI-vs-AI mistakes with parked player, full-race stats assertions per difficulty, determinism (same pro race twice, identical total/leadChanges/mistakes).
- **Probe (`tools/probe-chase.mjs`, 6 AUTO races):** rookie P1 leadChanges 6, aiPassYou 3, mistakes 3 (0 ahead-of-you), maxAiLead 0.2 s, spread 2.5 s; **pro P1 leadChanges 6, aiPassYou 3, mistakes 2 (1 ahead-of-you), maxAiLead 0.1 s, spread 1.1 s**; legend P2 (Kenji wins) leadChanges 5, aiPassYou 3, mistakes 2 (1 ahead), maxAiLead 0.1 s, spread 0.6 s; pro 0.97 P1 leadChanges 12, aiPassYou 6, mistakes 5 (4 ahead), maxAiLead 0.2 s; pro 0.94 P4 (Kenji wins) leadChanges 17, aiPassYou 10, mistakes 7 (7 ahead), maxAiLead 0.9 s; legend 0.97 P3 (Kenji wins) leadChanges 10, aiPassYou 6, mistakes 2 (2 ahead), maxAiLead 0.5 s. **AI wins 3 of 6 probe races; no lapping anywhere; max AI lead 0.1–0.9 s everywhere.** Contacts run higher than last round (tighter field): player 35–46 bumps on skill-1.0 races, up to 101 for one rival in the pro-0.94 race — gentle rubs (4 px, 85%), still under the 80/car test cap on the standard races; the results-screen tip now calls it out ("You bumped rivals 52 times — give them room").
- **shoot-mistake.py: PASS** (`screenshots/chase-round/m1-mistake.png`, `m2-mistake-wide.png`): toast captured in DOM ("Mara clipped the barrier!"), mistakeActive true at raceTime 0.5 and 6.3, player P5 → P4 (re-passed); M2 frame shows the named toast live ("Kenji clipped the barrier!" — an organic mistake fired mid-race) with the tower showing Mara dropped to +1.5 s. 0 errors.
- **shoot-round.py: PASS** (`screenshots/chase-round/c1–c5`): title, coast chase (whole field within 0.8 s, SLIPSTREAM live), hood, cover, results AUTO **P1, 56.633 s, field spread 1.3 s, Kenji fastest lap 18.200**; 0 console/page errors, 0 failed requests.
- **verify.py: PASS** — title loads; full 3-lap race on real keyboard **P5, 72.2 s** (same as last round); 0 console/page errors, 0 failed requests.
- **verify-hfps.py: PASS** — countdown observed `3 → 2 → 1 → GO!` in order, phase `countdown → racing`, fpsEMA 47; 0 errors.
- **Dossier:** text **163,630** (< 163,840, **210 spare, NO cut marker**), **two fresh builds byte-identical** (`out/dossier-a` vs `out/dossier-b`, `diff -r` clean, 793,582 bytes).
- **Test repo:** pushed to `ssjeje998-afk/starforge-playtest`, `racing/` replaced, commit **`8edbf28bf7229d5362f96a18f3ce830e08d59b03`** (kept 103 entries, dropped 23 under `racing/`); Pages verified HTTP 200 for index and `src/ai.js`. Playtest: https://ssjeje998-afk.github.io/starforge-playtest/racing/
- **Time check at completion:** ~10:15 Beijing Dec 3, ~17.75 hours left to the Dec 4, 04:00 deadline; **this round made the 02:00 auto-submit** (`sunset-gp-3d-submit-if-silent` takes the latest verified version — this one, commit 8edbf28b).

## Strong-chase round (2026-12-03, user playtest verdict 19:02)

User verdict: "赛车还是不行，那个 AI 追不上我。你想办法让 AI 追上我，刚才的这个问题还没有修，没有做好啊" + "其他赛车跟我穷追不舍，能超过我，超过我之后呢，再想办法撞护栏还是怎样？" + "不能每次让我轻松地赢" — in REAL play the AI still could not catch him and he won easily; the chase-pressure round did not fix it for him.

### 1. Why the probes lied

The chase-pressure round validated against AUTO (a perfect driver) as the player and reported "AI wins 3/6". The user's hands are FASTER than AUTO, so in his play the AI never closed. Measured: AUTO 1.0 on pro does 56.8 s; skill is a clean faster-player knob (1.05 → 54.7 s, 1.10 → 52.6 s, 1.15 → 50.6 s, ~−2 s per +0.05). Drift steering gives NO gain (56.6–56.9 s) — the drift hypothesis is dead. The fast reference is AUTO at skill 1.10 (≈4 s faster than AUTO 1.0; 1.15 ≈ 6 s faster). Ground truth is the user's playtest, not the AUTO probes.

### 2. Root causes (measured)

- `cornerSpeedLimit` is curvature-bound, so the chase boost does nothing in corners; closing rate at +8% is only ~30 px/s, so a 3 s gap takes ~40 s to close.
- The boost is proportional to the gap, so it fades to zero as the gap closes (Zeno) — the AI hovers 1–2 s behind and never reaches telegraph range (~240 px).
- Personal-space repulsion pushes a chasing car ~70 px lateral, outside the 55 px telegraph window, so the AI never even tries to pass.
- The pass commit bonus (+4%) is too weak to complete a pass, and the no-ramming rule + off-line speed loss stall it.
- Mistakes are suppressed during a pass commit, so a stuck commit kills the whole lead-change loop.

### 3. Changes (`game/src/ai.js` only; new probes in `tools/`)

- DIFFICULTY: rookie chaseBoost 0.05→0.15, chaseEase 0.06→0.12; pro chaseBoost 0.08→0.30, chaseEase 0.10→0.07; legend chaseBoost 0.10→0.35, chaseEase 0.12→0.08. (aiPace/aiMax/playerMax unchanged.)
- `chaseMultiplier` ramp kept at 3 s (a 1 s ramp experiment saturated at full boost for any gap and could not tell a fast player from a slow one — it beat AUTO and still lost to the fast reference; contacts exploded to 190).
- Pass commit bonus 1.04 → 1.12; telegraph lateral window 55 → 80 px.
- **Pace floor (new, `paceFloor(playerAvg, aiMax)`, exported and unit-tested):** when behind and race.time > 5, `extra = clamp(playerAvg / (aiMax × 1.06) − 1, 0, 0.15)`; `want = max(want, 1 + extra)`. The gap alone cannot tell a fast player (~460 px/s avg) from a slow one (~430 px/s, AUTO) — both leave the AI ~0.3 s behind. The player's average speed since GO can. Never overrides the ease (only while behind).
- Mistake ahead bonus +0.07 → +0.10, cap 0.20 → 0.25 (max case (0.06+0.10)×1.5 = 0.24).

### 4. Verification

- **Logic tests: 129/129** (was 116) — new: `paceFloor` unit tests (0 slow, ~0 AUTO, +0.07 fast, cap 0.15, 0 at par), chase values re-pinned (full boost 1.30, full ease 0.93), mistake max 0.24, fast-reference full races (pro + legend, skill 1.10) asserting the AI passes the fast player, difficulty bands re-measured (AUTO: rookie P3, pro P2, legend P4), mistake-ahead checked in aggregate (per-race luck: the AI is only just ahead ~1 s, so it rarely meets a corner entry while ahead).
- **Sweep (`tools/probe-sweep.mjs`, 8 races):** vs FAST 1.10 — rookie P1 (0 passes, easy mode by design), pro P1 (22 leadChanges, 11 aiPassYou), legend P3 (Lena wins, 22 leadChanges, 12 aiPassYou, 1 mistake ahead); vs FAST 1.15 — pro P3 (Kenji wins, 16 leadChanges, 9 aiPassYou, 1 ahead), legend P1 (12 leadChanges, 6 aiPassYou); vs AUTO 1.0 — rookie P3, pro P2, legend P4 (35/20 leadChanges). **AI wins 2 of 5 fast-reference races (40%), overtakes the player in 4 of 5; the player still wins 3 of 5.** Mistakes fire ahead of the player in 4 of 8 races. Max AI lead ≤1.3 s everywhere; contacts all under the 80/car cap (max 57). Time-to-close is N/A as a number — the gap never opens past 3 s (maxGap 0.3–2.5 s), so the field is on the player's bumper from the start.
- **verify.py: PASS** — title loads; full 3-lap race on real keyboard P5, 72.3 s; 0 console/page errors, 0 failed requests.
- **verify-hfps.py: PASS** — countdown 2 → 1 → GO! in order, phase racing, fpsEMA 48; 0 errors.
- **shoot-round.py: PASS** (`screenshots/chase-round/c1–c5`): title, coast chase (behindGap 0.17 s), hood (P2, an organic mistake fired mid-shot), cover (behindGap 0.085 s), results AUTO P1, 54.4 s; 0 errors.
- **shoot-mistake.py: PASS** (`screenshots/chase-round/m1-mistake.png`, `m2-mistake-wide.png`): toast "Mara clipped the barrier!" in DOM, mistakeActive true at raceTime 1.3 and 5.8, player P5 → P4 (re-passed); 0 errors.
- **Dossier:** the round's code growth pushed the text over the cap (cut marker, 1,909 bytes of source left out). Fixed by trimming ~3,500 bytes of comments in `ai.js` only (behaviour untouched). Final: text **162,126** (< 163,840, **1,714 spare, NO cut marker**), **two fresh builds byte-identical** (`out-a` vs `out-b`, `diff -r` clean). Note: the budget is comfortable again, but the same rule stands — future code additions need a matching comment trim if the text approaches the cap.
- **Test repo:** pushed to `ssjeje998-afk/starforge-playtest`, `racing/` replaced, commit **`9db3cc0535aa05b219178d8f0e8f627022b1a11d`**; playtest: https://ssjeje998-afk.github.io/starforge-playtest/racing/
- **Time check at completion:** ~19:25 Beijing Dec 3, ~8.5 hours left to the Dec 4, 04:00 deadline; **this round made the 02:00 auto-submit** (`sunset-gp-3d-submit-if-silent` takes the latest verified version — this one, commit 9db3cc05).

## What the parent still has to do

- **NOT submitted.** Submission repo `ssjeje998-afk/sunset-gp` untouched. To submit the 3D version: push `sunset-gp-3d/` to the submission repo (or replace its contents), then run the usual `makefun bundle` flow with the parent's session. Note the blind-round rule from the 2D submission: each round judges only the latest entry whose grade finished — submit the 3D version with enough time for grading before the Dec 4, 04:00 final.
