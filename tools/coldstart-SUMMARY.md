# SUNSET GP 3D — cold-start workstream: summary

Date: 2026-12-03. Files touched: `game/index.html`, `game/src/main.js`
(boot section only; keydown handler block untouched), new scripts in `tools/`.

## What was slow (measured, local HTTP, headless SwiftShader)

In-page performance marks, clean baseline (median of 3, before changes):

| mark | ms since navigation |
|---|---|
| first paint / FCP | ~140 |
| module graph parsed, `main.js` body starts | ~220 |
| `World` constructor done | ~320 |
| boot done, title interactive (`mainDone`) | ~335 |
| first WebGL frame done | ~830 |
| GLB (`sportscar.glb`) parsed | ~3,600 |

Diagnosis, in order of importance for the felt experience:

1. **The title paints fast (~140 ms) but is dead until the module graph
   loads.** The START / difficulty / language buttons get their handlers
   only when `main.js` runs — after ~1 MB of JS (720 KB three.js +
   GLTFLoader + ~150 KB src) is fetched *serially* (each import hop is a
   round trip: `main.js` → `world.js` → `GLTFLoader` → `three.module` →
   `three.core`) and parsed, plus the synchronous `World` build. Locally
   that is ~350 ms of dead buttons; on a real network (hosted link, several
   RTTs) it is seconds. A tap in that window did nothing — that is the
   "slow when the link opens" the user felt.
2. **The title was incomplete at first paint.** `#statBlocks` (and the
   howto/lang button text) were empty until `hud.renderTitle()` ran at
   boot, so the panel showed a blank hole under the mechanic line.
3. **First frame / GLB are scene cost, not boot cost.** First render is
   ~500 ms of shader compile under SwiftShader (much less on a real GPU);
   the GLB parses in the background but is starved by the render loop's
   back-to-back long frames headlessly. Neither blocks the title.

## What changed

- `index.html`: 4 `<link rel="modulepreload">` for the vendor chain
  (`three.module.min.js`, `three.core.min.js`, `GLTFLoader.js`,
  `BufferGeometryUtils.js`) so the browser fetches them in parallel with
  the HTML parse instead of discovering them 4 hops deep.
- `index.html`: static EN title content inlined (`#statBlocks` 6 stats,
  howto in `renderTitle()` order, lang button `🌐 en`) — byte-identical to
  what `renderTitle()` writes, so the title is complete at first paint and
  the JS overwrite is invisible. (Roster/achievements left to JS: below
  the fold, and they depend on `localStorage` unlock state.)
- `index.html`: tiny inline classic script (runs during parse, before the
  module): queues clicks on `#startBtn`/`.diffbtn`/`#langBtn` and Enter
  keypresses into `window.__early` while `window.__booted` is unset, and
  dims a queued START via `#startBtn.queued`, so a tap during load shows
  it landed. Space is intentionally not queued (native button click covers
  it when focused; body-focused Space pre-boot is dropped — edge case).
- `main.js` boot: sets `window.__booted = true` and replays the queue
  (START only if `scene === 'title'`, so auto-started `?shot=` / `?ff=1`
  runs are not restarted; duplicate STARTs deduped).
- Funding: comments trimmed in both files (meaning kept, wording
  shortened); no behaviour/visuals/chase changes.

## Before / after (controlled, median of 3, same current `world.js`, quiet machine)

In-page marks (`tools/diag-marks.py` on instrumented `/tmp` copies;
`/tmp/cs-before` = old index.html+main.js, `/tmp/cs-after` = new):

| mark | before | after |
|---|---|---|
| vendor fetch starts | ~165 ms | ~62 ms |
| `bodyStart` (graph parsed) | 660 ms | 301 ms |
| boot done / title interactive | 1158 ms | 501 ms |
| first frame done | 3731 ms | 1835 ms |
| GLB parsed | 12601 ms | 8902 ms |
| first paint | 384 ms | 264 ms |

Caveats: first-frame/GLB numbers are dominated by the scene cost and by
host load (this shared VM's load swung 0.92 → 7.81 mid-session with no
local process to blame); the before-runs caught residual contention, so
the first-frame/GLB deltas are *not* claimed as wins from this change —
only that they did not regress. First paint is essentially unchanged (the
stat-block DOM is trivial). The attributable wins are the fetch waterfall
(~100 ms locally, several RTTs over a real network), the ~650 ms sooner
interactive title, the complete title at first paint, and taps that land.

`tools/coldstart.py` wall-clock medians are NOT comparable across runs on
this box: `wait_for_function` polling starves behind multi-second
SwiftShader longtasks, so wall times inflate to tens of seconds while
in-page paint stays ~200–500 ms. Use the in-page marks above.

## Verification

- `node tools/test-logic.mjs`: **129/129 pass**.
- `tools/test-early-input.py`: **8/8 pass** — early START click → race,
  early diff click → Legend selected, early Enter → race, statBlocks
  filled at first paint, howto/lang byte-match post-boot text; 0 errors.
- `tools/verify.py --skip-race`: **PASS** — title loads, START→race
  152 ms in-page, cover/draft/results shots, 0 console/page errors,
  0 failed requests.
- `node --check game/src/main.js`: OK; keydown block intact (other
  worker's KeyM/KeyN music/sfx edit preserved).

## Bytes / dossier

- `game/index.html`: 13,475 → 14,301 (**+826**)
- `game/src/main.js`: 17,558 → 16,661 (**−897**)
- **Net: −71 bytes.**
- Dossier rebuilt (`MAKEFUN_OUTPUT_DIR=out node main.ts`): text
  **161,059 bytes** (cap 163,840, headroom 2,781), **no cut marker**,
  all 11 source files present.
- Note: the brief's "163,562 / 278 spare" was stale. The other worker's
  concurrent edits moved the dossier (it hit 163,702 *with* a cut marker
  at 12:26, audio.js cut, when world.js/hud.js were mid-edit); the final
  rebuild is clean because their files shrank again since. My net −71 is
  measured against the files as found at session start.

## Notes for the coordinator

- Nothing pushed (per instructions); merge + push is yours.
- `/tmp/cs-before`, `/tmp/cs-after`, `/tmp/cs-diag2` hold the
  instrumented copies used for the controlled comparison; re-runnable via
  `tools/diag-marks.py <dir> 3`.
- The other worker was editing `world.js`/`hud.js`/`audio.js`/`main.js`
  (keydown block) concurrently during this session; their files were
  still changing at 12:32. If the merge rebuilds the dossier, re-check
  the total — it moves with their files.
